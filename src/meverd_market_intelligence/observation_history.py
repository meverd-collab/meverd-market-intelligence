"""Immutable, in-memory observation history and conservative change detection.

This module does not persist data or infer disappearance from a missing result.
Every unique observation ID is retained; unchanged snapshots are coalesced only
in the derived event stream, never removed from the observation ledger.
"""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
from typing import Any, Iterable

from .models import MarketObservation


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _source_key(observation: MarketObservation) -> str:
    if observation.source_record_id:
        identity = "record:" + observation.source_record_id
    elif observation.source_url:
        identity = "url:" + observation.source_url
    else:
        # Without a stable source reference, do not guess that two records match.
        identity = "observation:" + observation.observation_id
    return observation.source.value + "|" + identity


def _state(observation: MarketObservation) -> dict[str, Any]:
    payload = observation.to_dict()
    return {
        "price": payload["price"],
        "availability": payload["availability"],
        "product": payload["product"],
        "seller": payload["seller"],
        "record_type": payload["record_type"],
        "evidence_type": payload["evidence_type"],
    }


def _explicit_timestamp(collection: Any, keys: tuple[str, ...]) -> str | None:
    if not isinstance(collection, dict):
        return None
    for key in keys:
        value = collection.get(key)
        if not isinstance(value, str) or not value.strip():
            continue
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            continue
        if parsed.tzinfo is not None and parsed.utcoffset() is not None:
            return parsed.isoformat()
    return None


def build_observation_history(
    observations: Iterable[MarketObservation],
) -> dict[str, dict[str, Any]]:
    """Build per-listing histories without mutating or discarding source observations.

    Stable grouping uses source + source_record_id, then source + source_url.
    If neither exists, observation_id is used, deliberately preventing a guessed
    cross-snapshot join. Repeated observation IDs with different payloads fail.
    """
    grouped: dict[str, list[MarketObservation]] = {}
    seen_ids: dict[str, str] = {}

    for observation in observations:
        if not isinstance(observation, MarketObservation):
            raise TypeError("history accepts MarketObservation instances only")
        serialized = _canonical_json(observation.to_dict())
        previous = seen_ids.get(observation.observation_id)
        if previous is not None:
            if previous != serialized:
                raise ValueError("observation_id_collision_with_different_payload")
            continue
        seen_ids[observation.observation_id] = serialized
        grouped.setdefault(_source_key(observation), []).append(observation)

    histories: dict[str, dict[str, Any]] = {}
    for key, items in grouped.items():
        ordered = sorted(items, key=lambda item: (item.observed_at, item.observation_id))
        serialized_items = [item.to_dict() for item in ordered]
        events: list[dict[str, Any]] = []
        unchanged_count = 0
        previous_state: dict[str, Any] | None = None

        for index, item in enumerate(ordered):
            current = _state(item)
            event_types: list[str] = []
            if previous_state is None:
                event_types.append("first_seen")
            else:
                if previous_state["price"] != current["price"]:
                    event_types.append("price_changed")
                if previous_state["availability"] != current["availability"]:
                    event_types.append("availability_changed")
                metadata_keys = ("product", "seller", "record_type", "evidence_type")
                if any(previous_state[name] != current[name] for name in metadata_keys):
                    event_types.append("metadata_changed")
                if not event_types:
                    unchanged_count += 1

            collection = item.collection
            collection_time = _explicit_timestamp(collection, ("collected_at", "collection_time"))
            source_updated_at = _explicit_timestamp(collection, ("source_updated_at",))
            for event_type in event_types:
                events.append({
                    "event_id": hashlib.sha256(
                        (key + "|" + item.observation_id + "|" + event_type).encode("utf-8")
                    ).hexdigest(),
                    "event_type": event_type,
                    "observation_id": item.observation_id,
                    "observed_at": item.observed_at.isoformat(),
                    "collection_time": collection_time,
                    "source_updated_at": source_updated_at,
                    "previous_value": None if previous_state is None else (
                        previous_state["price"] if event_type == "price_changed" else
                        previous_state["availability"] if event_type == "availability_changed" else
                        {name: previous_state[name] for name in ("product", "seller", "record_type", "evidence_type")}
                    ),
                    "current_value": (
                        current["price"] if event_type == "price_changed" else
                        current["availability"] if event_type == "availability_changed" else
                        {name: current[name] for name in ("product", "seller", "record_type", "evidence_type")}
                    ),
                })
            previous_state = current

        first, last = ordered[0], ordered[-1]
        histories[key] = {
            "history_schema_version": "observation-history-v1",
            "source_key": key,
            "source": first.source.value,
            "source_record_id": first.source_record_id,
            "source_url": first.source_url,
            "first_seen_at": first.observed_at.isoformat(),
            "last_seen_at": last.observed_at.isoformat(),
            "observation_count": len(ordered),
            "unchanged_snapshot_count": unchanged_count,
            "observations": serialized_items,
            "events": events,
            "current_state": _state(last),
            "presence_status": "unknown",
            "absence_note": "Absence from a partial or unverified scan is not evidence of disappearance.",
        }
    return histories


def classify_presence(
    source_key: str,
    *,
    seen_source_keys: Iterable[str],
    scan_complete: bool,
    scan_scope_id: str | None = None,
    expected_scan_scope_id: str | None = None,
) -> dict[str, Any]:
    """Classify presence; 'disappeared' requires an explicitly complete matching scan.

    A caller must attest that the scan is complete for the same stable scope.
    Otherwise absence is reported as unknown, never as disappearance.
    """
    seen = set(seen_source_keys)
    if source_key in seen:
        status = "present"
        reason = "source_key_observed_in_scan"
    elif (
        scan_complete is True
        and isinstance(scan_scope_id, str) and scan_scope_id.strip()
        and scan_scope_id == expected_scan_scope_id
    ):
        status = "disappeared"
        reason = "absent_from_explicitly_complete_matching_scan_scope"
    else:
        status = "unknown"
        reason = "absence_not_proven_by_complete_matching_scan"
    return {
        "source_key": source_key,
        "presence_status": status,
        "reason": reason,
        "scan_complete": scan_complete is True,
        "scan_scope_id": scan_scope_id,
        "expected_scan_scope_id": expected_scan_scope_id,
    }
