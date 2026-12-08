"""Deterministic offline integration of the Phase 2 review pipeline.

This module consumes already-collected MarketObservation objects. It performs no
network access, persistence, scheduling, SKU auto-confirmation, or external action.
"""
from __future__ import annotations

from datetime import datetime
from itertools import combinations
from typing import Any, Iterable

from .models import MarketObservation
from .sku_identity import compare_sku_identity, extract_sku_identity
from .price_normalization import normalize_comparable_price
from .observation_history import build_observation_history
from .opportunity_signals import evaluate_opportunity, rank_opportunities


def _validated_observations(observations: Iterable[MarketObservation]) -> list[MarketObservation]:
    items = list(observations)
    if any(not isinstance(item, MarketObservation) for item in items):
        raise TypeError("observations must contain MarketObservation instances")
    by_id: dict[str, MarketObservation] = {}
    for item in items:
        previous = by_id.get(item.observation_id)
        if previous is not None and previous.to_dict() != item.to_dict():
            raise ValueError("observation_id_collision_with_different_payload")
        by_id[item.observation_id] = item
    return sorted(by_id.values(), key=lambda item: (item.observed_at, item.observation_id))


def _validated_review_groups(
    reviewed_groups: Iterable[dict[str, Any]] | None,
    observations_by_id: dict[str, MarketObservation],
) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    assigned: set[str] = set()
    seen_skus: set[str] = set()
    for group in reviewed_groups or []:
        if not isinstance(group, dict):
            raise TypeError("reviewed_groups must contain dictionaries")
        ids = group.get("observation_ids")
        decision = group.get("decision")
        if not isinstance(ids, list) or not ids or not all(isinstance(x, str) and x for x in ids):
            raise ValueError("reviewed_group_observation_ids_required")
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate_observation_id_in_reviewed_group")
        if any(oid not in observations_by_id for oid in ids):
            raise ValueError("reviewed_group_contains_unknown_observation")
        if any(oid in assigned for oid in ids):
            raise ValueError("observation_assigned_to_multiple_reviewed_groups")
        if not isinstance(decision, dict):
            raise ValueError("review_decision_required")
        sku_id = decision.get("confirmed_sku_id")
        if (
            decision.get("status") != "confirmed"
            or not isinstance(sku_id, str) or not sku_id.strip()
            or not isinstance(decision.get("reviewer_reference"), str)
            or not decision["reviewer_reference"].strip()
            or not isinstance(decision.get("rationale"), str)
            or not decision["rationale"].strip()
        ):
            raise ValueError("reviewed_group_requires_confirmed_sku_reviewer_and_rationale")
        sku_id = sku_id.strip()
        if sku_id in seen_skus:
            raise ValueError("confirmed_sku_id_used_by_multiple_review_groups")
        seen_skus.add(sku_id)
        assigned.update(ids)
        groups.append({
            "observation_ids": sorted(ids),
            "decision": dict(decision, confirmed_sku_id=sku_id),
        })
    return sorted(groups, key=lambda group: group["decision"]["confirmed_sku_id"])


def _identity_pair_report(
    items: list[MarketObservation],
    *,
    max_identity_pairs: int,
) -> dict[str, Any]:
    if isinstance(max_identity_pairs, bool) or not isinstance(max_identity_pairs, int) or max_identity_pairs < 0:
        raise ValueError("max_identity_pairs_must_be_non_negative_integer")
    by_source: dict[str, int] = {}
    for item in items:
        by_source[item.source.value] = by_source.get(item.source.value, 0) + 1
    total_pairs = len(items) * (len(items) - 1) // 2
    same_source_pairs = sum(count * (count - 1) // 2 for count in by_source.values())
    eligible_pair_count = total_pairs - same_source_pairs
    results: list[dict[str, Any]] = []
    for left, right in combinations(items, 2):
        if left.source == right.source:
            continue
        if len(results) >= max_identity_pairs:
            break
        comparison = compare_sku_identity(left, right)
        results.append({
            "left_observation_id": left.observation_id,
            "right_observation_id": right.observation_id,
            "comparison": comparison,
        })
    return {
        "rule": "cross-source-pairwise-review-only-v1",
        "eligible_pair_count": eligible_pair_count,
        "evaluated_pair_count": len(results),
        "max_identity_pairs": max_identity_pairs,
        "truncated": len(results) < eligible_pair_count,
        "pairs": results,
        "note": "Pair suggestions never confirm SKU identity or merge source records.",
    }


def build_opportunity_review_report(
    observations: Iterable[MarketObservation],
    *,
    reviewed_groups: Iterable[dict[str, Any]] | None = None,
    as_of: datetime,
    max_age_days: int = 30,
    max_identity_pairs: int = 5000,
) -> dict[str, Any]:
    """Build the complete, JSON-compatible human-review report from offline inputs.

    reviewed_groups is an explicit human decision ledger. Each entry has:
      {"observation_ids": ["..."], "decision": {
        "status": "confirmed", "confirmed_sku_id": "...",
        "reviewer_reference": "...", "rationale": "..."
      }}
    Observations absent from that ledger remain separate, unconfirmed candidates.
    """
    if not isinstance(as_of, datetime) or as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of_must_be_timezone_aware")
    if isinstance(max_age_days, bool) or not isinstance(max_age_days, int) or max_age_days < 0:
        raise ValueError("max_age_days_must_be_non_negative_integer")

    items = _validated_observations(observations)
    by_id = {item.observation_id: item for item in items}
    groups = _validated_review_groups(reviewed_groups, by_id)
    assigned = {oid for group in groups for oid in group["observation_ids"]}

    identity = {
        item.observation_id: extract_sku_identity(item)
        for item in items
    }
    pair_report = _identity_pair_report(items, max_identity_pairs=max_identity_pairs)
    history = build_observation_history(items)

    candidate_inputs: list[tuple[list[MarketObservation], dict[str, Any] | None]] = []
    for group in groups:
        candidate_inputs.append(
            ([by_id[oid] for oid in group["observation_ids"]], group["decision"])
        )
    for item in items:
        if item.observation_id not in assigned:
            candidate_inputs.append(([item], None))

    candidates: list[dict[str, Any]] = []
    quote_audit: list[dict[str, Any]] = []
    for candidate_items, decision in candidate_inputs:
        sku_id = decision["confirmed_sku_id"] if decision else None
        quotes = [
            normalize_comparable_price(item, confirmed_sku_id=sku_id)
            for item in candidate_items
        ]
        quote_audit.extend(quotes)
        candidates.append(evaluate_opportunity(
            candidate_items,
            quotes,
            review_decision=decision,
            as_of=as_of,
            max_age_days=max_age_days,
        ))

    ranked = rank_opportunities(candidates)
    return {
        "report_schema_version": "opportunity-review-report-v1",
        "generated_at": as_of.isoformat(),
        "input_summary": {
            "observation_count": len(items),
            "reviewed_group_count": len(groups),
            "unreviewed_observation_count": len(items) - len(assigned),
            "source_counts": {
                source: sum(1 for item in items if item.source.value == source)
                for source in sorted({item.source.value for item in items})
            },
        },
        "identity_review": {
            "extractions_by_observation_id": identity,
            "pairwise_suggestions": pair_report,
        },
        "price_normalization": {
            "rule": "asking-price-per-explicit-package-unit-v1",
            "quote_count": len(quote_audit),
            "comparable_quote_count": sum(1 for quote in quote_audit if quote["comparable"]),
            "quotes": quote_audit,
            "note": "Only reviewer-confirmed groups can produce comparable quotes.",
        },
        "observation_history": {
            "history_schema_version": "observation-history-v1",
            "listing_count": len(history),
            "listings": history,
            "persistence": "in_memory_only",
        },
        "candidates": candidates,
        "ranked_candidates": ranked,
        "governance": {
            "human_review_required": True,
            "sku_auto_confirmation": False,
            "source_record_merging": False,
            "external_network_calls": False,
            "persistent_storage": False,
            "scheduled_execution": False,
            "commercial_actions_authorized": False,
            "score_interpretation": "Evidence readiness only; not demand, profitability, ROI, or probability of success.",
        },
    }
