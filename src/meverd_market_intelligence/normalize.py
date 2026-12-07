"""Conservative normalization helpers; original source values are preserved."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Any

from .models import (
    EvidenceType,
    MarketObservation,
    Price,
    Quality,
    RecordType,
    Source,
)


_DIGIT_TRANSLATION = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize_digits(value: str) -> str:
    return value.translate(_DIGIT_TRANSLATION)


def normalize_title(value: str) -> str:
    """Normalize Unicode and whitespace without guessing product identity."""
    value = unicodedata.normalize("NFKC", normalize_digits(value))
    value = value.replace("ي", "ی").replace("ك", "ک")
    value = re.sub(r"\s+", " ", value).strip()
    return value.casefold()


def normalize_observation(payload: dict[str, Any]) -> MarketObservation:
    """Build a canonical record from adapter output; never infer missing facts."""
    observed_at = datetime.fromisoformat(str(payload["observed_at"]).replace("Z", "+00:00"))
    raw = payload.get("raw")
    if not isinstance(raw, dict):
        raise ValueError("raw must be supplied as an object")

    price_data = payload.get("price")
    price = None
    if price_data is not None:
        price = Price(
            amount=price_data.get("amount"),
            currency=price_data.get("currency", "unknown"),
            price_kind=price_data.get("price_kind", "unknown"),
            original_text=price_data.get("original_text"),
        )

    quality_data = payload.get("quality") or {}
    return MarketObservation(
        observation_id=str(payload["observation_id"]),
        source=Source(payload["source"]),
        observed_at=observed_at,
        record_type=RecordType(payload["record_type"]),
        evidence_type=EvidenceType(payload["evidence_type"]),
        quality=Quality(
            grade=quality_data.get("grade", "unrated"),
            issues=tuple(quality_data.get("issues", ())),
        ),
        raw=raw,
        source_record_id=payload.get("source_record_id"),
        source_url=payload.get("source_url"),
        product=payload.get("product"),
        seller=payload.get("seller"),
        price=price,
        availability=payload.get("availability"),
        collection=payload.get("collection"),
    )
