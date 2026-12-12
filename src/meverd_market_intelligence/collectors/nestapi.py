"""Read-only, paginated NestAPI adapters for Digikala and Basalam."""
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
ENDPOINTS = {"digikala": f"{BASE_URL}/search-digikala", "basalam": f"{BASE_URL}/search-basalam"}
MAX_RESPONSE_BYTES = 1_000_000
DIGIKALA_PAGE_SIZE = 20
MAX_PAGES = 1000  # Emergency loop guard; normal termination is source-driven.


class SourceRequestError(RuntimeError):
    """A source request failed or returned an invalid response."""

    def __init__(self, message: str, *, status_code: int | None = None, provider_code: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.provider_code = provider_code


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
        toman, rial = _numeric(data.get("toman")), _numeric(data.get("rial"))
        if toman is not None:
            return Price(toman, "IRT", "asking", data.get("formatted"))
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
        seller = {"name": seller_data.get("title"), "rating": seller_data.get("rating")}
        product = {"title": title or None, "title_en": item.get("title_en"), "image": item.get("image")}
    else:
        seller_data = item.get("vendor") if isinstance(item.get("vendor"), dict) else {}
        seller = {"id": seller_data.get("id"), "name": seller_data.get("name"),
                  "identifier": seller_data.get("identifier"), "city": seller_data.get("city")}
        product = {"title": title or None, "image": item.get("photo"), "category": item.get("category")}
    price = _price(source, item)
    issues = []
    if not source_id:
        issues.append("missing_source_record_id")
    if not url:
        issues.append("missing_source_url")
    if not title:
        issues.append("missing_product_title")
    if price is None:
        issues.append("missing_or_unusable_asking_price")
    seed = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    identity = f"{source}:{source_id or 'unknown'}:{observed_at.isoformat()}:{digest}"
    return MarketObservation(
        observation_id=hashlib.sha256(identity.encode("utf-8")).hexdigest(),
        source=Source(source), observed_at=observed_at, record_type=RecordType.PRODUCT_LISTING,
        evidence_type=EvidenceType.ASKING_PRICE if price is not None else EvidenceType.LISTING_PRESENCE,
        quality=Quality(grade="unrated", issues=tuple(issues)), raw=item,
        source_record_id=source_id, source_url=url, product=product, seller=seller, price=price,
        availability=("available" if item.get("is_available") is True else
                      "unavailable" if item.get("is_available") is False else "unknown"),
        collection={"provider": "NestAPI", "adapter": f"nestapi_{source}"},
    )


def _validate_envelope(payload: Any, source: str) -> Any:
    if not isinstance(payload, dict):
        raise SourceRequestError(f"{source}: response root must be a JSON object")
    if payload.get("success") is not True:
        raise SourceRequestError(f"{source}: provider did not report success: {payload.get('error')!r}")
    if "data" not in payload:
        raise SourceRequestError(f"{source}: response is missing data")
    return payload["data"]


def parse_digikala(payload: Any, *, observed_at: datetime | None = None) -> list[MarketObservation]:
    data = _validate_envelope(payload, "digikala")
    if not isinstance(data, list):
        raise SourceRequestError("digikala: data must be an array")
    if any(not isinstance(item, dict) for item in data):
        raise SourceRequestError("digikala: each product must be an object")
    timestamp = _aware(observed_at)
    return [_observation("digikala", item, timestamp) for item in data]


def parse_basalam(payload: Any, *, observed_at: datetime | None = None) -> list[MarketObservation]:
    data = _validate_envelope(payload, "basalam")
    if not isinstance(data, dict) or not isinstance(data.get("products"), list):
        raise SourceRequestError("basalam: data.products must be an array")
    products = data["products"]
    if any(not isinstance(item, dict) for item in products):
        raise SourceRequestError("basalam: each product must be an object")
    timestamp = _aware(observed_at)
    return [_observation("basalam", item, timestamp) for item in products]


def _page_rows(payload: Any, source: str) -> list[dict[str, Any]]:
    data = _validate_envelope(payload, source)
    if source == "digikala":
        if not isinstance(data, list):
            raise SourceRequestError("digikala: data must be an array")
        rows = data
    else:
        if not isinstance(data, dict) or not isinstance(data.get("products"), list):
            raise SourceRequestError("basalam: data.products must be an array")
        rows = data["products"]
    if any(not isinstance(item, dict) for item in rows):
        raise SourceRequestError(f"{source}: each result must be an object")
    return rows


def _fingerprint(rows: list[dict[str, Any]]) -> str:
    encoded = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class NestApiClient:
    """Paginate documented page parameters; retain every returned record."""
    def __init__(self, timeout: float = 20.0, max_response_bytes: int = MAX_RESPONSE_BYTES):
        if timeout <= 0 or max_response_bytes <= 0:
            raise ValueError("timeout and max_response_bytes must be positive")
        self.timeout, self.max_response_bytes = timeout, max_response_bytes
        self.last_search_meta: dict[str, Any] = {}
        self.last_search_meta_by_source: dict[str, dict[str, Any]] = {}

    def _get_json(self, url: str, source: str) -> Any:
        request = Request(url, headers={"Accept": "application/json",
            "User-Agent": "MEVERD-Market-Intelligence/0.1 (read-only)"})
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read(self.max_response_bytes + 1)
        except HTTPError as exc:
            # Only documented no-result codes are treated as an empty page;
            # a generic 404 must not hide a broken endpoint.
            error_payload = {}
            try:
                error_payload = json.loads(exc.read(self.max_response_bytes + 1).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError, OSError):
                pass
            error = error_payload.get("error", {}) if isinstance(error_payload, dict) else {}
            code = error.get("code") if isinstance(error, dict) else error
            detail = ""
            if isinstance(error, dict):
                detail = error.get("message") or error.get("detail") or error.get("details") or ""
            if exc.code == 404 and code in {"NO_RESULTS", "NO_PRODUCTS_FOUND"}:
                return {"success": True, "data": [] if source == "digikala" else {"products": []}}
            diagnostic = f"; detail={str(detail)[:500]}" if detail else ""
            raise SourceRequestError(
                f"{source}: HTTP {exc.code} ({code or 'unspecified'}){diagnostic}",
                status_code=exc.code, provider_code=str(code) if code else None,
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise SourceRequestError(f"{source}: request failed: {exc}") from exc
        if len(raw) > self.max_response_bytes:
            raise SourceRequestError(f"{source}: response exceeded {self.max_response_bytes} bytes")
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SourceRequestError(f"{source}: response was not valid UTF-8 JSON") from exc

    def search(self, source: str, query: str, *, limit: int | None = None,
               page_size: int = DIGIKALA_PAGE_SIZE, max_pages: int = MAX_PAGES) -> list[MarketObservation]:
        if source not in ENDPOINTS:
            raise ValueError("source must be 'digikala' or 'basalam'")
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        if limit is not None and limit < 1:
            raise ValueError("limit must be positive when supplied")
        if page_size < 1 or max_pages < 1:
            raise ValueError("page_size and max_pages must be positive")
        all_rows, seen_pages, requests = [], set(), 0
        reason = "max_pages_safety_guard"
        for page in range(1, max_pages + 1):
            params = {"q": query.strip(), "page": str(page)}
            if source == "digikala":
                params["limit"] = str(page_size)
            payload = self._get_json(ENDPOINTS[source] + "?" + urlencode(params), source)
            rows = _page_rows(payload, source)
            requests += 1
            if not rows:
                reason = "empty_page"
                break
            fingerprint = _fingerprint(rows)
            if fingerprint in seen_pages:
                reason = "repeated_page"
                break
            seen_pages.add(fingerprint)
            all_rows.extend(rows)
            if limit is not None and len(all_rows) >= limit:
                all_rows = all_rows[:limit]
                reason = "explicit_result_limit"
                break
            if source == "digikala" and len(rows) < page_size:
                reason = "short_page"
                break
        timestamp = datetime.now(timezone.utc)
        parsed = (parse_digikala({"success": True, "data": all_rows}, observed_at=timestamp)
                  if source == "digikala" else
                  parse_basalam({"success": True, "data": {"products": all_rows}}, observed_at=timestamp))
        unique = {item.observation_id: item for item in parsed}
        meta = {
            "pages_fetched": requests, "raw_results": len(all_rows),
            "unique_observations": len(unique), "termination_reason": reason,
            "page_size": page_size if source == "digikala" else None,
            "max_pages_guard": max_pages,
        }
        self.last_search_meta = meta
        self.last_search_meta_by_source[source] = meta
        return list(unique.values())
