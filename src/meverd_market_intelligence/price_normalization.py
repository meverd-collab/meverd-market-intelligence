"""Conservative, evidence-gated normalization of asking prices.

This module never edits source observations. It converts only explicitly known
currency and package quantities, and requires a human-confirmed SKU identifier.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from .models import EvidenceType, MarketObservation
from .normalize import normalize_digits


_CURRENCY_TEXT = (
    (re.compile(r"(?:تومان|تومن)", re.I), "IRT"),
    (re.compile(r"ریال", re.I), "IRR"),
)
_UNIT_ALIASES = {
    "roll": "roll", "رول": "roll", "حلقه": "roll",
    "sheet": "sheet", "برگ": "sheet",
    "piece": "piece", "قطعه": "piece", "عدد": "piece",
    "device": "device", "دستگاه": "device",
}


def _display_currency(price: Any) -> str | None:
    text = price.original_text or ""
    found = {
        currency for pattern, currency in _CURRENCY_TEXT
        if pattern.search(normalize_digits(text))
    }
    return next(iter(found)) if len(found) == 1 else None


def _currency_conflict(observation: MarketObservation) -> bool:
    price = observation.price
    if price is None:
        return False
    text = price.original_text or ""
    found = {
        currency for pattern, currency in _CURRENCY_TEXT
        if pattern.search(normalize_digits(text))
    }
    if len(found) > 1:
        return True
    display = next(iter(found)) if found else None
    return price.currency in {"IRR", "IRT"} and display is not None and display != price.currency


def _explicit_currency(observation: MarketObservation) -> str | None:
    price = observation.price
    if price is None or _currency_conflict(observation):
        return None
    if price.currency in {"IRR", "IRT"}:
        return price.currency
    return _display_currency(price)


def _package_quantity(observation: MarketObservation) -> tuple[Decimal | None, str | None]:
    from .sku_identity import extract_sku_identity

    identity = extract_sku_identity(observation)
    package = identity.get("package")
    if not isinstance(package, dict):
        return None, None
    try:
        quantity = Decimal(str(package.get("quantity")))
    except (InvalidOperation, TypeError, ValueError):
        return None, None
    raw_unit = str(package.get("unit") or "").strip().casefold()
    unit = _UNIT_ALIASES.get(raw_unit)
    if quantity <= 0 or not quantity.is_finite():
        return None, None
    return quantity, unit


def _decimal_text(value: Decimal) -> str:
    rendered = format(value.normalize(), "f")
    return rendered if "." in rendered else rendered + ".0"


def normalize_comparable_price(
    observation: MarketObservation,
    *,
    confirmed_sku_id: str | None = None,
) -> dict[str, Any]:
    """Return a per-sellable-unit IRR quote, or explicit blockers.

    confirmed_sku_id must be the same reviewer-assigned identifier for every
    observation whose prices are intended to be compared. A similarity score
    or strong SKU candidate is not confirmation. Only available asking prices
    are handled; verified transactions are kept separate.
    """
    blockers: list[str] = []
    price = observation.price

    if not isinstance(confirmed_sku_id, str) or not confirmed_sku_id.strip():
        blockers.append("sku_identity_not_human_confirmed")
    if price is None or price.amount is None:
        blockers.append("price_amount_missing")
    if observation.evidence_type != EvidenceType.ASKING_PRICE:
        blockers.append("evidence_is_not_asking_price")
    if price is not None and price.price_kind != "asking":
        blockers.append("price_kind_not_asking")
    currency_conflict = _currency_conflict(observation)
    currency = _explicit_currency(observation)
    if currency_conflict:
        blockers.append("currency_field_display_text_conflict")
    elif currency is None:
        blockers.append("currency_unknown_or_unverified")
    if observation.availability != "available":
        blockers.append("availability_not_confirmed_available")

    quantity, unit = _package_quantity(observation)
    if quantity is None:
        blockers.append("package_quantity_missing_or_invalid")
    if unit is None:
        blockers.append("sale_unit_unknown_or_ambiguous")

    result: dict[str, Any] = {
        "comparable": False,
        "blockers": blockers,
        "observation_id": observation.observation_id,
        "source": observation.source.value,
        "observed_at": observation.observed_at.isoformat(),
        "confirmed_sku_id": confirmed_sku_id.strip() if isinstance(confirmed_sku_id, str) and confirmed_sku_id.strip() else None,
        "raw_amount": price.amount if price else None,
        "raw_currency": price.currency if price else None,
        "raw_price_text": price.original_text if price else None,
        "normalized_currency": None,
        "package_quantity": _decimal_text(quantity) if quantity is not None else None,
        "sale_unit": unit,
        "price_per_unit": None,
        "normalization_rule": "asking-price-per-explicit-package-unit-v1",
    }
    if blockers:
        return result

    assert price is not None and price.amount is not None
    assert currency is not None and quantity is not None and unit is not None
    try:
        amount = Decimal(str(price.amount))
    except (InvalidOperation, TypeError, ValueError):
        result["blockers"] = ["price_amount_invalid"]
        return result
    if not amount.is_finite() or amount < 0:
        result["blockers"] = ["price_amount_invalid"]
        return result

    # One Toman equals ten Rial. Raw amount and currency remain in the result.
    amount_irr = amount * (Decimal("10") if currency == "IRT" else Decimal("1"))
    per_unit = amount_irr / quantity
    result.update({
        "comparable": True,
        "blockers": [],
        "normalized_currency": "IRR",
        "normalized_package_amount": _decimal_text(amount_irr),
        "price_per_unit": _decimal_text(per_unit),
        "sale_unit": unit,
        "currency_conversion": "1 IRT = 10 IRR" if currency == "IRT" else "1 IRR = 1 IRR",
    })
    return result


def compare_normalized_prices(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    """Compare two normalized quotes only for the same confirmed SKU and unit."""
    blockers: list[str] = []
    if left.get("comparable") is not True or right.get("comparable") is not True:
        blockers.append("one_or_both_prices_not_comparable")
    left_sku, right_sku = left.get("confirmed_sku_id"), right.get("confirmed_sku_id")
    if not left_sku or left_sku != right_sku:
        blockers.append("confirmed_sku_id_mismatch")
    if left.get("normalization_rule") != right.get("normalization_rule"):
        blockers.append("normalization_rule_mismatch")
    if left.get("normalized_currency") != right.get("normalized_currency"):
        blockers.append("normalized_currency_mismatch")
    if not left.get("sale_unit") or left.get("sale_unit") != right.get("sale_unit"):
        blockers.append("sale_unit_mismatch")

    result = {
        "comparable": not blockers,
        "blockers": blockers,
        "confirmed_sku_id": left_sku if left_sku == right_sku else None,
        "sale_unit": left.get("sale_unit") if left.get("sale_unit") == right.get("sale_unit") else None,
        "currency": left.get("normalized_currency") if left.get("normalized_currency") == right.get("normalized_currency") else None,
        "left_price_per_unit": left.get("price_per_unit"),
        "right_price_per_unit": right.get("price_per_unit"),
        "left_observation_id": left.get("observation_id"),
        "right_observation_id": right.get("observation_id"),
    }
    if blockers:
        return result

    left_value = Decimal(str(left["price_per_unit"]))
    right_value = Decimal(str(right["price_per_unit"]))
    result["absolute_difference"] = _decimal_text(abs(left_value - right_value))
    result["lower_asking_price_observation"] = (
        left.get("observation_id") if left_value <= right_value else right.get("observation_id")
    )
    return result
