"""Typed canonical records used by all marketplace adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class Source(StrEnum):
    TOROB = "torob"
    DIVAR = "divar"
    DIGIKALA = "digikala"
    BASALAM = "basalam"
    OTHER = "other"


class RecordType(StrEnum):
    PRODUCT_LISTING = "product_listing"
    CLASSIFIED_LISTING = "classified_listing"
    SEARCH_RESULT = "search_result"
    SELLER_PROFILE = "seller_profile"
    OTHER = "other"


class EvidenceType(StrEnum):
    ASKING_PRICE = "asking_price"
    LISTING_PRESENCE = "listing_presence"
    SELLER_COUNT = "seller_count"
    AVAILABILITY_SIGNAL = "availability_signal"
    VERIFIED_TRANSACTION = "verified_transaction"
    OTHER = "other"


@dataclass(frozen=True)
class Price:
    amount: float | None
    currency: str
    price_kind: str = "asking"
    original_text: str | None = None

    def __post_init__(self) -> None:
        if self.amount is not None and self.amount < 0:
            raise ValueError("price amount cannot be negative")
        if self.currency not in {"IRR", "IRT", "USD", "other", "unknown"}:
            raise ValueError(f"unsupported currency: {self.currency}")
        if self.price_kind not in {"asking", "transaction_verified", "range", "unknown"}:
            raise ValueError(f"unsupported price kind: {self.price_kind}")


@dataclass(frozen=True)
class Quality:
    grade: str = "unrated"
    issues: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.grade not in {"A", "B", "C", "D", "unrated"}:
            raise ValueError(f"unsupported quality grade: {self.grade}")


@dataclass(frozen=True)
class MarketObservation:
    observation_id: str
    source: Source
    observed_at: datetime
    record_type: RecordType
    evidence_type: EvidenceType
    quality: Quality
    raw: dict[str, Any]
    source_record_id: str | None = None
    source_url: str | None = None
    product: dict[str, Any] | None = None
    seller: dict[str, Any] | None = None
    price: Price | None = None
    availability: str | None = None
    collection: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if not self.observation_id.strip():
            raise ValueError("observation_id is required")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("observed_at must be timezone-aware")
        if self.availability not in {None, "available", "unavailable", "unknown"}:
            raise ValueError("invalid availability value")
        if not isinstance(self.raw, dict):
            raise ValueError("raw must be an object")

    def to_dict(self) -> dict[str, Any]:
        return {
            "observation_id": self.observation_id,
            "source": self.source.value,
            "source_record_id": self.source_record_id,
            "source_url": self.source_url,
            "observed_at": self.observed_at.isoformat(),
            "record_type": self.record_type.value,
            "evidence_type": self.evidence_type.value,
            "product": self.product,
            "seller": self.seller,
            "price": None if self.price is None else {
                "amount": self.price.amount,
                "currency": self.price.currency,
                "price_kind": self.price.price_kind,
                "original_text": self.price.original_text,
            },
            "availability": self.availability,
            "quality": {"grade": self.quality.grade, "issues": list(self.quality.issues)},
            "collection": self.collection,
            "raw": self.raw,
        }
