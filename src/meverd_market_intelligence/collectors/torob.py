"""Bounded, read-only adapter for Torob's public product search endpoint.

This adapter records search-card observations only. Seller-offer collection,
currency verification, and product matching remain separate follow-up work.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..models import EvidenceType, MarketObservation, Quality, RecordType, Source


SEARCH_URL = "https://api.torob.com/v4/base-product/search/"
MAX_RESPONSE_BYTES = 1_000_000
UUID_RE = re.compile(r"/p/([0-9a-fA-F-]{36})(?:/|$)")


class TorobRequestError(RuntimeError):
    """Torob request failed or returned an invalid response."""


def _product_id(card: dict[str, Any]) -> str | None:
    for key in ("random_key", "prk", "product_key"):
        value = card.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    for key in ("web_client_absolute_url", "url", "page_url"):
        value = card.get(key)
        if isinstance(value, str):
            match = UUID_RE.search(value)
            if match:
                return match.group(1)
    return None


def _rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        values = payload
    elif isinstance(payload, dict):
        values = []
        for key in ("results", "products", "items"):
            candidate = payload.get(key)
            if isinstance(candidate, list):
                values = candidate
                break
    else:
        raise TorobRequestError("torob: response root must be an object or array")

    if any(not isinstance(item, dict) for item in values):
        raise TorobRequestError("torob: each search result must be an object")
    return values


def parse_torob(
    payload: Any,
    *,
    observed_at: datetime | None = None,
    limit: int = 5,
) -> list[MarketObservation]:
    if not 1 <= limit <= 5:
        raise ValueError("limit must be between 1 and 5")
    timestamp = observed_at or datetime.now(timezone.utc)
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("observed_at must be timezone-aware")

    observations = []
    for card in _rows(payload)[:limit]:
        product_id = _product_id(card)
        title = (
            card.get("name1") or card.get("title") or card.get("name")
            or card.get("product_name")
        )
        title = title if isinstance(title, str) and title.strip() else None
        url = (
            card.get("web_client_absolute_url")
            or card.get("url")
            or card.get("page_url")
        )
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            url = None

        # Torob's search-card price unit/currency is not independently confirmed.
        # Preserve the raw value but do not publish it as a normalized price.
        raw_price = card.get("price")
        issues = []
        if not product_id:
            issues.append("missing_source_record_id")
        if not title:
            issues.append("missing_product_title")
        if not url:
            issues.append("missing_source_url")
        if raw_price is not None:
            issues.append("torob_search_price_currency_and_unit_unverified")

        seed = json.dumps(card, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        identity = f"torob:{product_id or seed}:{timestamp.isoformat()}"
        observation_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()

        observations.append(MarketObservation(
            observation_id=observation_id,
            source=Source.TOROB,
            source_record_id=product_id,
            source_url=url,
            observed_at=timestamp,
            record_type=RecordType.SEARCH_RESULT,
            evidence_type=EvidenceType.LISTING_PRESENCE,
            product={
                "title": title,
                "image": card.get("image") or card.get("image_url"),
                "source_price_raw": raw_price,
                "source_price_currency_status": "unknown_needs_manual_confirmation",
                "source_price_unit_status": "unknown_needs_manual_confirmation",
            },
            seller=None,
            price=None,
            availability="unknown",
            quality=Quality(grade="unrated", issues=tuple(issues)),
            collection={"provider": "Torob", "adapter": "torob_public_search"},
            raw=card,
        ))
    return observations


class TorobClient:
    """One bounded GET request to Torob search; no seller-page fan-out."""

    def __init__(
        self,
        timeout: float = 20.0,
        max_response_bytes: int = MAX_RESPONSE_BYTES,
    ):
        if timeout <= 0 or max_response_bytes <= 0:
            raise ValueError("timeout and max_response_bytes must be positive")
        self.timeout = timeout
        self.max_response_bytes = max_response_bytes

    def search(self, query: str, *, limit: int = 5) -> list[MarketObservation]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        if not 1 <= limit <= 5:
            raise ValueError("limit must be between 1 and 5")

        url = SEARCH_URL + "?" + urlencode({
            "q": query.strip(),
            "page": 0,
            "size": limit,
        })
        request = Request(url, headers={
            "Accept": "application/json",
            "User-Agent": "MEVERD-Market-Intelligence/0.1 (read-only)",
        })
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read(self.max_response_bytes + 1)
        except HTTPError as exc:
            raise TorobRequestError(f"torob: HTTP {exc.code}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise TorobRequestError(f"torob: request failed: {exc}") from exc

        if len(raw) > self.max_response_bytes:
            raise TorobRequestError(
                f"torob: response exceeded {self.max_response_bytes} bytes"
            )
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise TorobRequestError("torob: response was not valid UTF-8 JSON") from exc
        return parse_torob(payload, limit=limit)
