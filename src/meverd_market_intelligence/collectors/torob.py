"""Read-only, paginated adapter for Torob's public product search and seller offers."""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..models import EvidenceType, MarketObservation, Price, Quality, RecordType, Source

SEARCH_URL = "https://api.torob.com/v4/base-product/search/"
SELLERS_URL = "https://api.torob.com/v4/base-product/sellers/"
MAX_RESPONSE_BYTES = 1_000_000
DEFAULT_PAGE_SIZE = 50
MAX_PAGES = 1000  # Emergency loop guard; normal termination is source-driven.
UUID_RE = re.compile(r"/p/([0-9a-fA-F-]{36})(?:/|$)")


class TorobRequestError(RuntimeError):
    """Torob request failed or returned an invalid response."""

    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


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


def _canonical_product_url(product_id: str | None) -> str | None:
    if not isinstance(product_id, str):
        return None
    try:
        canonical_id = str(UUID(product_id))
    except (ValueError, AttributeError):
        return None
    return f"https://torob.com/p/{canonical_id}/"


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


def _fingerprint(rows: list[dict[str, Any]]) -> str:
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def parse_torob(
    payload: Any, *, observed_at: datetime | None = None, limit: int | None = None,
) -> list[MarketObservation]:
    if limit is not None and limit < 1:
        raise ValueError("limit must be positive when supplied")
    timestamp = observed_at or datetime.now(timezone.utc)
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("observed_at must be timezone-aware")
    cards = _rows(payload)
    if limit is not None:
        cards = cards[:limit]
    observations = []
    for card in cards:
        product_id = _product_id(card)
        title = card.get("name1") or card.get("title") or card.get("name") or card.get("product_name")
        title = title if isinstance(title, str) and title.strip() else None
        url = card.get("web_client_absolute_url") or card.get("url") or card.get("page_url")
        if isinstance(url, str) and url.startswith("/p/"):
            url = "https://torob.com" + url
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            url = _canonical_product_url(product_id)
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
        digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
        identity = f"torob:{product_id or 'unknown'}:{timestamp.isoformat()}:{digest}"
        observation_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        observations.append(MarketObservation(
            observation_id=observation_id, source=Source.TOROB,
            source_record_id=product_id, source_url=url, observed_at=timestamp,
            record_type=RecordType.SEARCH_RESULT, evidence_type=EvidenceType.LISTING_PRESENCE,
            product={
                "title": title, "image": card.get("image") or card.get("image_url"),
                "source_price_raw": raw_price,
                "source_price_currency_status": "unknown_needs_manual_confirmation",
                "source_price_unit_status": "unknown_needs_manual_confirmation",
            },
            seller=None, price=None, availability="unknown",
            quality=Quality(grade="unrated", issues=tuple(issues)),
            collection={"provider": "Torob", "adapter": "torob_public_search"},
            raw=card,
        ))
    return observations


def _seller_rows(payload: Any) -> tuple[list[dict[str, Any]], int | None]:
    if isinstance(payload, list):
        values, reported_count = payload, None
    elif isinstance(payload, dict):
        values = []
        for key in ("results", "products", "items", "sellers"):
            candidate = payload.get(key)
            if isinstance(candidate, list):
                values = candidate
                break
        count = payload.get("count")
        reported_count = count if isinstance(count, int) and not isinstance(count, bool) else None
    else:
        raise TorobRequestError("torob sellers: response root must be an object or array")
    if any(not isinstance(item, dict) for item in values):
        raise TorobRequestError("torob sellers: each offer must be an object")
    return values, reported_count


def parse_torob_sellers(
    payload: Any, *, product_id: str, product_title: str | None = None,
    product_url: str | None = None, observed_at: datetime | None = None,
    limit: int | None = None,
) -> list[MarketObservation]:
    if not isinstance(product_id, str) or not product_id.strip():
        raise ValueError("product_id is required")
    if limit is not None and limit < 1:
        raise ValueError("limit must be positive when supplied")
    timestamp = observed_at or datetime.now(timezone.utc)
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("observed_at must be timezone-aware")
    rows, reported_count = _seller_rows(payload)
    if limit is not None:
        rows = rows[:limit]
    observations = []
    for index, row in enumerate(rows):
        raw_price = row.get("price")
        numeric_price = raw_price if isinstance(raw_price, (int, float)) and not isinstance(raw_price, bool) and math.isfinite(float(raw_price)) and float(raw_price) >= 0 else None
        shop_id = row.get("shop_id")
        shop_name = row.get("shop_name") or row.get("shop_name2")
        availability_raw = row.get("availability")
        if availability_raw is True or availability_raw in ("available", "موجود", "موجود است"):
            availability = "available"
        elif availability_raw is False or availability_raw in ("unavailable", "ناموجود"):
            availability = "unavailable"
        else:
            availability = "unknown"
        issues = []
        if shop_id is None and not shop_name:
            issues.append("missing_seller_identity")
        if raw_price is None:
            issues.append("missing_seller_price")
        else:
            issues.append("torob_seller_price_currency_and_unit_unverified")
        if row.get("is_price_unreliable") is True:
            issues.append("source_marks_price_unreliable")
        seller_key = str(shop_id) if shop_id is not None else str(shop_name or f"row-{index}")
        raw_seed = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        identity = f"torob-seller:{product_id}:{seller_key}:{raw_seed}:{timestamp.isoformat()}"
        observation_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        observations.append(MarketObservation(
            observation_id=observation_id, source=Source.TOROB,
            source_record_id=f"{product_id}:seller:{seller_key}",
            source_url=product_url if isinstance(product_url, str) else None,
            observed_at=timestamp, record_type=RecordType.PRODUCT_LISTING,
            evidence_type=EvidenceType.ASKING_PRICE if numeric_price is not None else EvidenceType.LISTING_PRESENCE,
            product={
                "title": product_title, "torob_product_id": product_id,
                "source_price_raw": raw_price,
                "source_price_currency_status": "unknown_needs_manual_confirmation",
                "source_price_unit_status": "unknown_needs_manual_confirmation",
                "seller_offer_count_reported": reported_count,
            },
            seller={"id": shop_id, "name": shop_name, "availability_raw": availability_raw,
                    "price_unreliable": bool(row.get("is_price_unreliable", False))},
            price=Price(numeric_price, "unknown", "asking", str(raw_price)) if numeric_price is not None else None,
            availability=availability, quality=Quality(grade="unrated", issues=tuple(issues)),
            collection={"provider": "Torob", "adapter": "torob_public_seller_offers"}, raw=row,
        ))
    return observations


class TorobClient:
    """Paginate public search until a short/repeated page or emergency guard."""
    def __init__(self, timeout: float = 20.0, max_response_bytes: int = MAX_RESPONSE_BYTES):
        if timeout <= 0 or max_response_bytes <= 0:
            raise ValueError("timeout and max_response_bytes must be positive")
        self.timeout, self.max_response_bytes = timeout, max_response_bytes
        self.last_search_meta: dict[str, Any] = {}

    def _get_json(self, url: str, label: str) -> Any:
        request = Request(url, headers={"Accept": "application/json",
            "User-Agent": "MEVERD-Market-Intelligence/0.1 (read-only)"})
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read(self.max_response_bytes + 1)
        except HTTPError as exc:
            # Preserve a short provider diagnostic and expose the status for safe circuit-breaking.
            detail = ""
            try:
                detail = exc.read(1200).decode("utf-8", errors="replace").strip()
            except OSError:
                pass
            suffix = f" ({detail[:500]})" if detail else ""
            raise TorobRequestError(f"{label}: HTTP {exc.code}{suffix}", status_code=exc.code) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise TorobRequestError(f"{label}: request failed: {exc}") from exc
        if len(raw) > self.max_response_bytes:
            raise TorobRequestError(f"{label}: response exceeded {self.max_response_bytes} bytes")
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise TorobRequestError(f"{label}: response was not valid UTF-8 JSON") from exc

    def search(self, query: str, *, limit: int | None = None, page_size: int = DEFAULT_PAGE_SIZE,
               max_pages: int = MAX_PAGES) -> list[MarketObservation]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        if limit is not None and limit < 1:
            raise ValueError("limit must be positive when supplied")
        if page_size < 1 or max_pages < 1:
            raise ValueError("page_size and max_pages must be positive")
        all_rows, seen_pages, requests = [], set(), 0
        reason = "max_pages_safety_guard"
        for page in range(max_pages):
            payload = self._get_json(SEARCH_URL + "?" + urlencode({
                "q": query.strip(), "page": page, "size": page_size,
            }), "torob")
            cards = _rows(payload)
            requests += 1
            if not cards:
                reason = "empty_page"
                break
            fingerprint = _fingerprint(cards)
            if fingerprint in seen_pages:
                reason = "repeated_page"
                break
            seen_pages.add(fingerprint)
            all_rows.extend(cards)
            if limit is not None and len(all_rows) >= limit:
                all_rows = all_rows[:limit]
                reason = "explicit_result_limit"
                break
            if len(cards) < page_size:
                reason = "short_page"
                break
        rows = parse_torob(all_rows)
        unique = {item.observation_id: item for item in rows}
        self.last_search_meta = {
            "pages_fetched": requests, "raw_results": len(all_rows),
            "unique_observations": len(unique), "termination_reason": reason,
            "page_size": page_size, "max_pages_guard": max_pages,
        }
        return list(unique.values())

    def sellers(self, product_id: str, *, product_title: str | None = None,
                product_url: str | None = None, limit: int | None = None) -> list[MarketObservation]:
        if not isinstance(product_id, str) or not product_id.strip():
            raise ValueError("product_id must be a non-empty string")
        url = SELLERS_URL + "?" + urlencode({"prk": product_id.strip(), "list_type": "products_info"})
        payload = self._get_json(url, "torob sellers")
        return parse_torob_sellers(payload, product_id=product_id, product_title=product_title,
                                   product_url=product_url, limit=limit)
