"""Bounded, read-only NestAPI adapters for Digikala and Basalam.

Only the two verified endpoints are supported. No authentication, cookies,
proxies, browser automation, retries, or access-control circumvention.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..models import EvidenceType, MarketObservation, Price, Quality, RecordType, Source


BASE_URL = "https://open.nestapi.ir/apis-1"
ENDPOINTS = {
    "digikala": f"{BASE_URL}/search-digikala",
    "basalam": f"{BASE_URL}/search-basalam",
}
MAX_RESPONSE_BYTES = 1_000_000


class SourceRequestError(RuntimeError):
    """A source request failed or returned an invalid response."""


def _aware(value: datetime | None) -> datetime:
    result = value or datetime.now(timezone.utc)
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("observed_at must be timezone-aware")
    return result


def _numeric(value: Any) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(float(value)) or value < 0:
        return None
    return value


def _price(source: str, item: dict[str, Any]) -> Price | None:
    if source == "digikala":
        data = item.get("price")
        if not isinstance(data, dict):
            return None
        toman = _numeric(data.get("toman"))
        if toman is not None:
            return Price(toman, "IRT", "asking", data.get("formatted"))
        rial = _numeric(data.get("rial"))
        if rial is not None:
            return Price(rial, "IRR", "asking", data.get("formatted"))
        return None

    amount = _numeric(item.get("price"))
    if amount is None:
        amount = _numeric(item.get("primary_price"))
    if amount is None:
        return None
    formatted = item.get("price_formatted")
    formatted_text = formatted if isinstance(formatted, str) else None
    currency = "IRT" if formatted_text and ("تومان" in formatted_text or "تومن" in formatted_text) else "unknown"
    return Price(amount, currency, "asking", formatted_text)


def _observation(source: str, item: dict[str, Any], observed_at: datetime) -> MarketObservation:
    source_id = item.get("id")
    source_id = str(source_id) if source_id is not None else None
    title = item.get("title_fa") if source == "digikala" else item.get("title")
    if not isinstance(title, str):
        title = ""
    url = item.get("url")
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        url = None

    if source == "digikala":
        seller_data = item.get("seller") if isinstance(item.get("seller"), dict) else {}
        seller = {
            "name": seller_data.get("title"),
            "rating": seller_data.get("rating"),
        }
        product = {
            "title": title or None,
            "title_en": item.get("title_en"),
            "image": item.get("image"),
        }
        available = item.get("is_available")
    else:
        seller_data = item.get("vendor") if isinstance(item.get("vendor"), dict) else {}
        seller = {
            "id": seller_data.get("id"),
            "name": seller_data.get("name"),
            "identifier": seller_data.get("identifier"),
            "city": seller_data.get("city"),
        }
        product = {
            "title": title or None,
            "image": item.get("photo"),
            "category": item.get("category"),
        }
        available = item.get("is_available")

    price = _price(source, item)
    issues: list[str] = []
    if not source_id:
        issues.append("missing_source_record_id")
    if not url:
        issues.append("missing_source_url")
    if not title:
        issues.append("missing_product_title")
    if price is None:
        issues.append("missing_or_unusable_asking_price")

    canonical_seed = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    payload_digest = hashlib.sha256(canonical_seed.encode("utf-8")).hexdigest()
    identity = f"{source}:{source_id or 'unknown'}:{observed_at.isoformat()}:{payload_digest}"
    observation_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()

    return MarketObservation(
        observation_id=observation_id,
        source=Source(source),
        observed_at=observed_at,
        record_type=RecordType.PRODUCT_LISTING,
        evidence_type=EvidenceType.ASKING_PRICE if price is not None else EvidenceType.LISTING_PRESENCE,
        quality=Quality(grade="unrated", issues=tuple(issues)),
        raw=item,
        source_record_id=source_id,
        source_url=url,
        product=product,
        seller=seller,
        price=price,
        availability=("available" if available is True else "unavailable" if available is False else "unknown"),
        collection={"provider": "NestAPI", "adapter": f"nestapi_{source}"},
    )


def _validate_envelope(payload: Any, source: str) -> Any:
    if not isinstance(payload, dict):
        raise SourceRequestError(f"{source}: response root must be a JSON object")
    if payload.get("success") is not True:
        error = payload.get("error")
        raise SourceRequestError(f"{source}: provider did not report success: {error!r}")
    if "data" not in payload:
        raise SourceRequestError(f"{source}: response is missing data")
    return payload["data"]


def parse_digikala(payload: Any, *, observed_at: datetime | None = None) -> list[MarketObservation]:
    data = _validate_envelope(payload, "digikala")
    if not isinstance(data, list):
        raise SourceRequestError("digikala: data must be an array")
    timestamp = _aware(observed_at)
    if any(not isinstance(item, dict) for item in data):
        raise SourceRequestError("digikala: each product must be an object")
    return [_observation("digikala", item, timestamp) for item in data]


def parse_basalam(payload: Any, *, observed_at: datetime | None = None) -> list[MarketObservation]:
    data = _validate_envelope(payload, "basalam")
    if not isinstance(data, dict) or not isinstance(data.get("products"), list):
        raise SourceRequestError("basalam: data.products must be an array")
    timestamp = _aware(observed_at)
    products = data["products"]
    if any(not isinstance(item, dict) for item in products):
        raise SourceRequestError("basalam: each product must be an object")
    return [_observation("basalam", item, timestamp) for item in products]


class NestApiClient:
    """Small standard-library client; one GET per selected source."""

    def __init__(self, timeout: float = 20.0, max_response_bytes: int = MAX_RESPONSE_BYTES):
        if timeout <= 0 or max_response_bytes <= 0:
            raise ValueError("timeout and max_response_bytes must be positive")
        self.timeout = timeout
        self.max_response_bytes = max_response_bytes

    def search(self, source: str, query: str, *, limit: int = 5, page: int = 1) -> list[MarketObservation]:
        if source not in ENDPOINTS:
            raise ValueError("source must be 'digikala' or 'basalam'")
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        if not 1 <= limit <= 5 or page != 1:
            raise ValueError("only limit 1..5 and first page are supported")

        params = {"q": query.strip()}
        if source == "digikala":
            params["limit"] = str(limit)
        else:
            params["page"] = "1"
        url = ENDPOINTS[source] + "?" + urlencode(params)
        request = Request(url, headers={
            "Accept": "application/json",
            "User-Agent": "MEVERD-Market-Intelligence/0.1 (read-only)",
        })
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read(self.max_response_bytes + 1)
        except HTTPError as exc:
            raise SourceRequestError(f"{source}: HTTP {exc.code}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise SourceRequestError(f"{source}: request failed: {exc}") from exc

        if len(raw) > self.max_response_bytes:
            raise SourceRequestError(f"{source}: response exceeded {self.max_response_bytes} bytes")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SourceRequestError(f"{source}: response was not valid UTF-8 JSON") from exc

        if source == "digikala":
            return parse_digikala(payload)
        return parse_basalam(payload)
