"""Evidence-readiness opportunity signals; never profitability or demand estimates."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
from typing import Any, Iterable

from .models import MarketObservation


def _decimal(value: Any) -> Decimal | None:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return result if result.is_finite() and result >= 0 else None


def _review_is_confirmed(decision: dict[str, Any] | None) -> bool:
    return bool(
        isinstance(decision, dict)
        and decision.get("status") == "confirmed"
        and isinstance(decision.get("confirmed_sku_id"), str)
        and decision["confirmed_sku_id"].strip()
        and isinstance(decision.get("reviewer_reference"), str)
        and decision["reviewer_reference"].strip()
        and isinstance(decision.get("rationale"), str)
        and decision["rationale"].strip()
    )


def evaluate_opportunity(
    observations: Iterable[MarketObservation],
    normalized_quotes: Iterable[dict[str, Any]],
    *,
    review_decision: dict[str, Any] | None,
    as_of: datetime,
    max_age_days: int = 30,
) -> dict[str, Any]:
    """Build a reproducible candidate ranked by evidence readiness, not profit."""
    if not isinstance(as_of, datetime) or as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of_must_be_timezone_aware")
    if isinstance(max_age_days, bool) or not isinstance(max_age_days, int) or max_age_days < 0:
        raise ValueError("max_age_days_must_be_non_negative_integer")

    items_by_id: dict[str, MarketObservation] = {}
    for item in observations:
        if not isinstance(item, MarketObservation):
            raise TypeError("observations must contain MarketObservation instances")
        previous = items_by_id.get(item.observation_id)
        if previous is not None and previous.to_dict() != item.to_dict():
            raise ValueError("observation_id_collision_with_different_payload")
        items_by_id[item.observation_id] = item
    items = sorted(items_by_id.values(), key=lambda item: (item.observed_at, item.observation_id))

    confirmed = _review_is_confirmed(review_decision)
    sku_id = review_decision["confirmed_sku_id"].strip() if confirmed else None
    quote_items = list(normalized_quotes)
    usable_quotes: list[dict[str, Any]] = []
    quote_blockers: list[str] = []
    seen_quote_observation_ids: set[str] = set()
    for quote in quote_items:
        if not isinstance(quote, dict):
            quote_blockers.append("normalized_quote_not_an_object")
            continue
        observation_id = quote.get("observation_id")
        if observation_id not in items_by_id:
            quote_blockers.append("quote_observation_not_in_candidate_evidence")
            continue
        if observation_id in seen_quote_observation_ids:
            quote_blockers.append("duplicate_quote_for_observation")
            continue
        seen_quote_observation_ids.add(observation_id)
        if not confirmed:
            quote_blockers.append("human_sku_confirmation_missing")
            continue
        if quote.get("comparable") is not True:
            quote_blockers.append("quote_not_comparable")
            continue
        if quote.get("confirmed_sku_id") != sku_id:
            quote_blockers.append("quote_confirmed_sku_id_mismatch")
            continue
        if quote.get("normalized_currency") != "IRR" or not quote.get("sale_unit"):
            quote_blockers.append("quote_currency_or_sale_unit_invalid")
            continue
        if _decimal(quote.get("price_per_unit")) is None:
            quote_blockers.append("quote_price_per_unit_invalid")
            continue
        usable_quotes.append(quote)

    sources = sorted({item.source.value for item in items})
    sellers = sorted({
        str(item.seller.get("seller_id") or item.seller.get("name") or item.seller.get("title")).strip()
        for item in items if isinstance(item.seller, dict)
        and (item.seller.get("seller_id") or item.seller.get("name") or item.seller.get("title"))
    })
    provenance_complete = bool(items) and all(item.source_record_id or item.source_url for item in items)
    newest = max((item.observed_at for item in items), default=None)
    age_days: float | None = None
    fresh = False
    if newest is not None:
        age_seconds = (as_of.astimezone(timezone.utc) - newest.astimezone(timezone.utc)).total_seconds()
        if age_seconds >= 0:
            age_days = age_seconds / 86400
            fresh = age_days <= max_age_days

    comparable_prices = [_decimal(quote["price_per_unit"]) for quote in usable_quotes]
    comparable_prices = [value for value in comparable_prices if value is not None]
    units = sorted({str(q["sale_unit"]) for q in usable_quotes})
    currencies = sorted({str(q["normalized_currency"]) for q in usable_quotes})
    same_quote_basis = len(units) == 1 and len(currencies) == 1 and len(comparable_prices) >= 2
    price_summary: dict[str, Any] | None = None
    if same_quote_basis:
        low, high = min(comparable_prices), max(comparable_prices)
        dispersion = None if low == 0 else (high - low) / low * Decimal("100")
        price_summary = {
            "currency": currencies[0],
            "sale_unit": units[0],
            "min_asking_price_per_unit": str(low),
            "max_asking_price_per_unit": str(high),
            "observed_asking_price_dispersion_pct": None if dispersion is None else str(dispersion.quantize(Decimal("0.01"))),
            "comparable_quote_count": len(comparable_prices),
            "interpretation": "Observed asking-price dispersion only; not margin, arbitrage, or profit.",
        }

    components = {
        "human_confirmed_identity": 20 if confirmed and items else 0,
        "multi_source_coverage": 20 if len(sources) >= 2 else 0,
        "comparable_price_evidence": 20 if len(usable_quotes) >= 2 and same_quote_basis else 0,
        "evidence_freshness": 15 if fresh else 0,
        "source_provenance": 15 if provenance_complete else 0,
        "seller_coverage": 10 if len(sellers) >= 2 else 0,
    }
    readiness_score = sum(components.values())
    missing_inputs: list[str] = []
    if not confirmed:
        missing_inputs.append("human-reviewed SKU confirmation with reviewer reference and rationale")
    if len(sources) < 2:
        missing_inputs.append("observations from at least two distinct marketplaces")
    if len(usable_quotes) < 2 or not same_quote_basis:
        missing_inputs.append("at least two comparable asking-price quotes for the same confirmed SKU and sale unit")
    if not fresh:
        missing_inputs.append("fresh timezone-aware observation within the configured age window")
    if not provenance_complete:
        missing_inputs.append("stable source record ID or source URL for every observation")
    if len(sellers) < 2:
        missing_inputs.append("seller identity evidence for at least two distinct sellers")
    missing_inputs.extend([
        "verified demand or transaction evidence",
        "sourced acquisition cost",
        "sourced shipping, tax, platform fees, and other operating costs",
        "working-capital and cash-cycle inputs",
    ])

    risks = [
        "Marketplace listings and seller counts are coverage/competition indicators, not sales or proven demand.",
        "Asking prices are not completed transaction prices.",
        "No margin, ROI, arbitrage, or profitability conclusion is calculated.",
    ]
    if not confirmed:
        risks.append("Product identity is not human-confirmed; price quotes are excluded from scoring.")
    if not provenance_complete:
        risks.append("Some observations lack a stable source record ID and source URL.")
    if not fresh:
        risks.append("Latest observation is missing, future-dated, or outside the freshness window.")
    if quote_blockers:
        risks.append("Some supplied normalized quotes were rejected: " + ", ".join(sorted(set(quote_blockers))[:8]))

    if not items:
        next_action, status = "reject", "insufficient_evidence"
    elif not confirmed:
        next_action, status = "human_review", "identity_review_required"
    elif not fresh:
        next_action, status = "monitor", "stale_evidence"
    elif len(usable_quotes) < 2 or len(sources) < 2:
        next_action, status = "investigate", "insufficient_comparable_evidence"
    elif readiness_score >= 80:
        next_action, status = "investigate", "evidence_ready_for_business_review"
    else:
        next_action, status = "monitor", "partial_evidence"

    title = next((str((item.product or {}).get("title")) for item in items if (item.product or {}).get("title")), None)
    observation_ids = [item.observation_id for item in items]
    stable_key = sku_id or "|".join(observation_ids)
    candidate_id = hashlib.sha256(stable_key.encode("utf-8")).hexdigest()[:20]
    evidence = []
    for item in items:
        claims = ["listing_presence"]
        if item.price is not None and item.price.amount is not None:
            claims.append("source_asking_price_field")
        if item.availability is not None:
            claims.append("source_availability_field")
        evidence.append({
            "observation_id": item.observation_id,
            "source": item.source.value,
            "observed_at": item.observed_at.isoformat(),
            "claim_supported": ", ".join(claims),
            "evidence_strength": "direct",
        })

    return {
        "candidate_schema_version": "opportunity-signal-v1",
        "candidate_id": candidate_id,
        "candidate_title": title,
        "status": status,
        "score_type": "evidence_readiness_not_profitability",
        "readiness_score": readiness_score,
        "score_components": components,
        "rule_version": "opportunity-evidence-readiness-v1",
        "identity": {
            "confirmed": confirmed,
            "confirmed_sku_id": sku_id,
            "reviewer_reference": review_decision.get("reviewer_reference") if confirmed else None,
            "review_rationale": review_decision.get("rationale") if confirmed else None,
            "observation_ids": observation_ids,
        },
        "coverage": {
            "marketplace_sources": sources,
            "source_count": len(sources),
            "observation_count": len(items),
            "distinct_seller_count": len(sellers),
            "seller_ids_or_names": sellers,
            "interpretation": "Coverage and competition context only; not demand or sales.",
        },
        "observation_window": {
            "first_observed_at": items[0].observed_at.isoformat() if items else None,
            "last_observed_at": newest.isoformat() if newest else None,
            "latest_age_days": None if age_days is None else round(age_days, 3),
            "fresh_within_max_age": fresh,
            "max_age_days": max_age_days,
            "as_of": as_of.isoformat(),
        },
        "price_summary": price_summary,
        "demand_assessment": {
            "level": "unknown",
            "basis": "No verified sales or demand source is supplied to this evaluator.",
            "verified_sales_available": False,
        },
        "unit_economics": None,
        "evidence": evidence,
        "rejected_quote_reasons": sorted(set(quote_blockers)),
        "missing_inputs": sorted(set(missing_inputs)),
        "risks": risks,
        "confidence": {
            "score": readiness_score / 100,
            "rationale": "This score measures evidence readiness only; it is not confidence in demand, margin, ROI, or profitability.",
        },
        "next_action": next_action,
    }


def rank_opportunities(candidates: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank candidate signals by evidence readiness with deterministic tie-breaking."""
    validated: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise TypeError("candidates must contain dictionaries")
        candidate_id = candidate.get("candidate_id")
        score = candidate.get("readiness_score")
        if candidate.get("score_type") != "evidence_readiness_not_profitability":
            raise ValueError("unsupported_candidate_score_type")
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            raise ValueError("candidate_id_required")
        if candidate_id in seen_ids:
            raise ValueError("duplicate_candidate_id")
        seen_ids.add(candidate_id)
        if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 100:
            raise ValueError("readiness_score_must_be_integer_0_to_100")
        validated.append(dict(candidate))
    ordered = sorted(validated, key=lambda item: (-item["readiness_score"], item["candidate_id"]))
    for index, candidate in enumerate(ordered, start=1):
        candidate["rank"] = index
        candidate["ranking_rule_version"] = "opportunity-evidence-readiness-ranking-v1"
    return ordered
