"""Deterministic evidence-quality checks, not commercial-success predictions."""

from __future__ import annotations

from datetime import datetime, timezone

from .models import EvidenceType, MarketObservation, Quality


def assess_observation(
    observation: MarketObservation,
    *,
    now: datetime | None = None,
    stale_after_days: int = 30,
) -> Quality:
    """Assess provenance, freshness, and consistency without inventing evidence."""
    if stale_after_days < 0:
        raise ValueError("stale_after_days cannot be negative")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")

    issues: list[str] = []
    if not observation.source_url and not observation.source_record_id:
        issues.append("missing_source_reference")
    if not observation.raw:
        issues.append("empty_raw_payload")

    age_days = (now - observation.observed_at).total_seconds() / 86400
    if age_days > stale_after_days:
        issues.append("stale_observation")
    if age_days < -1:
        issues.append("observation_timestamp_in_future")

    if observation.evidence_type == EvidenceType.ASKING_PRICE:
        if observation.price is None or observation.price.amount is None:
            issues.append("asking_price_missing_amount")
        elif observation.price.price_kind != "asking":
            issues.append("price_kind_conflicts_with_evidence_type")

    if observation.evidence_type == EvidenceType.VERIFIED_TRANSACTION:
        if observation.price is None or observation.price.amount is None:
            issues.append("verified_transaction_missing_amount")
        elif observation.price.price_kind != "transaction_verified":
            issues.append("transaction_evidence_not_verified_price")

    if issues:
        grade = "D" if "missing_source_reference" in issues else "C"
    else:
        grade = "B" if observation.price is not None else "A"

    return Quality(grade=grade, issues=tuple(issues))
