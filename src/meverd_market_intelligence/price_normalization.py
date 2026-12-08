"""Conservative, evidence-gated normalization of asking prices.

This module never edits source observations. It converts only explicitly known
currency and package quantities, and requires a human-confirmed SKU identity.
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
_SUPPORTED_PACKAGE_UNITS = frozenset(_UNIT_ALIASES.values())


def _explicit_currency(observation: MarketObservation) -> str | None:
    price = observation.price
    if price is None:
        return None
    if price.currency in {"IRR", "IRT"}:
        return price.currency
    text = price.original_text or ""
    for pattern, currency in _CURRENCY_TEXT:
        if pattern.search(normalize_digits(text)):
            return currency
    return None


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
    identity_confirmed: bool = False,
) -> dict[str, Any]:
    """Return a per-sellable-unit IRR quote, or explicit blockers.

    identity_confirmed must be supplied only after a human reviewer confirms
    the exact product/SKU across source records. A similarity candidate is not
    sufficient. Only asking prices for currently available offers are handled.
    """
    blockers: list[str] = []
    price = observation.price

    if not identity_confirmed:
        blockers.append("sku_identity_not_human_confirmed")
    if price is None or price.amount is None:
        blockers.append("price_amount_missing")
    if observation.evidence_type != EvidenceType.ASKING_PRICE:
        blockers.append("evidence_is_not_asking_price")
    if price is not None and price.price_kind != "asking":
        blockers.append("price_kind_not_asking")
    currency = _explicit_currency(observation)
    if currency is None:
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

    # One Toman equals ten Rial. The raw amount/currency remain in the result.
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
