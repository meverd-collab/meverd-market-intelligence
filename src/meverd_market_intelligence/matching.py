"""Conservative, deterministic cross-marketplace product match suggestions.

This module never merges source records. It emits reviewable pair candidates only.
"""

from __future__ import annotations

import hashlib
import itertools
import re
from typing import Iterable

from .models import MarketObservation
from .normalize import normalize_digits, normalize_title


_STOP_WORDS = {
    "و", "با", "برای", "از", "در", "به", "مدل", "نوع", "اصل", "جدید",
    "عدد", "عددی", "عدد", "مناسب", "محصول", "کالا", "فروش", "ارسال",
    "متر", "سانتی", "سانت", "میلی", "گرم", "کیلوگرم", "کیلو", "لیتر",
    "بسته", "بسته‌ای", "عدد", "تومان", "تومن", "ریال",
}
_COLORS = {
    "سفید", "مشکی", "سیاه", "قرمز", "آبی", "سبز", "زرد", "شفاف",
    "قهوه", "قهوه‌ای", "طلایی", "نقره", "نقره‌ای", "صورتی", "بنفش",
}
_VARIANTS = {
    "شفاف", "مات", "بی‌رنگ", "رنگی", "ضخیم", "نازک", "ضدآب",
    "یکبارمصرف", "یکبار", "چندبارمصرف", "استریل", "غیراستریل",
}
_UNIT_ALIASES = {
    "سانتی": "cm", "سانت": "cm", "cm": "cm",
    "میلی": "mm", "mm": "mm",
    "متر": "m", "m": "m",
    "یارد": "yard", "یاردی": "yard",
    "گرم": "g", "گرمی": "g", "g": "g",
    "کیلو": "kg", "کیلوگرم": "kg", "kg": "kg",
    "لیتر": "l", "لیتری": "l",
    "عدد": "count", "تایی": "count", "برگ": "sheet",
}
_SPEC_RE = re.compile(r"(?<!\w)(\d+(?:\.\d+)?)\s*(سانتی|سانت|cm|میلی|mm|متر|m|یاردی?|گرمی?|g|کیلوگرم|کیلو|kg|لیتری?|لیتر|عدد|تایی|برگ)?", re.I)


def _title(observation: MarketObservation) -> str:
    product = observation.product or {}
    value = product.get("title")
    return normalize_title(str(value)) if isinstance(value, str) else ""


_TOKEN_ALIASES = {
    # Common marketplace wording for the same broad product class.
    "نواری": "پهن",
    "نوارچسب": "پهن",
}


def _tokens(title: str) -> set[str]:
    tokens = {
        token for token in re.findall(r"[0-9a-zآ-ی]+", title)
        if token not in _STOP_WORDS and len(token) > 1
    }
    return {_TOKEN_ALIASES.get(token, token) for token in tokens}


def query_relevance(query: str, observation: MarketObservation) -> dict:
    """Classify title relevance to the submitted query without dropping source rows."""
    query_tokens = _tokens(normalize_title(query))
    title = _title(observation)
    title_tokens = _tokens(title)
    overlap = query_tokens & title_tokens
    score = round(len(overlap) / len(query_tokens), 4) if query_tokens else 0.0
    status = (
        "high" if score >= 0.75
        else "partial" if score >= 0.5
        else "low"
    )
    return {
        "observation_id": observation.observation_id,
        "source": observation.source.value,
        "score": score,
        "status": status,
        "matched_terms": sorted(overlap),
        "missing_terms": sorted(query_tokens - title_tokens),
    }


def _specs(title: str) -> set[tuple[str, str]]:
    value = normalize_digits(title)
    result = set()
    for number, unit in _SPEC_RE.findall(value):
        if unit:
            result.add((number.rstrip("0").rstrip(".") if "." in number else number, _UNIT_ALIASES.get(unit, unit)))
        elif len(number) >= 2:
            result.add((number, "bare"))
    return result


def _brand(title: str) -> str | None:
    match = re.search(r"(?:برند)\s+([0-9a-zآ-ی]+)", title)
    return match.group(1) if match else None


def _conflicts(left: str, right: str) -> list[str]:
    conflicts = []
    left_specs, right_specs = _specs(left), _specs(right)
    if left_specs and right_specs and left_specs != right_specs:
        conflicts.append("numeric_specification_conflict")
    elif bool(left_specs) != bool(right_specs):
        conflicts.append("specification_missing_on_one_side")
    left_colors = set(left.split()) & _COLORS
    right_colors = set(right.split()) & _COLORS
    if left_colors and right_colors and left_colors.isdisjoint(right_colors):
        conflicts.append("color_variant_conflict")
    left_brand, right_brand = _brand(left), _brand(right)
    if left_brand and right_brand and left_brand != right_brand:
        conflicts.append("explicit_brand_conflict")
    left_variants = set(left.split()) & _VARIANTS
    right_variants = set(right.split()) & _VARIANTS
    if left_variants and right_variants and left_variants.isdisjoint(right_variants):
        conflicts.append("product_variant_conflict")
    return conflicts


def compare_product_pair(
    left: MarketObservation,
    right: MarketObservation,
) -> dict:
    """Compare two observations without modifying or combining either record."""
    left_title, right_title = _title(left), _title(right)
    left_tokens, right_tokens = _tokens(left_title), _tokens(right_title)
    overlap = len(left_tokens & right_tokens)
    denominator = min(len(left_tokens), len(right_tokens))
    containment = overlap / denominator if denominator else 0.0
    union = len(left_tokens | right_tokens)
    jaccard = overlap / union if union else 0.0
    conflicts = _conflicts(left_title, right_title)
    same_source = left.source == right.source
    enough_identity = denominator >= 2 and bool(left_title and right_title)
    score = round((0.7 * containment + 0.3 * jaccard), 4) if enough_identity else 0.0
    if same_source:
        status = "same_source_not_cross_market_match"
    elif conflicts:
        status = "rejected_conflict"
    elif not enough_identity:
        status = "insufficient_identity"
    elif score >= 0.82:
        status = "high_confidence_candidate"
    elif score >= 0.62:
        status = "manual_review_candidate"
    else:
        status = "no_match"
    pair_seed = "|".join(sorted((left.observation_id, right.observation_id)))
    identity_candidate = status == "high_confidence_candidate"
    left_currency = left.price.currency if left.price is not None else None
    right_currency = right.price.currency if right.price is not None else None
    comparable_price_units = (
        identity_candidate
        and left.price is not None
        and right.price is not None
        and left_currency in {"IRR", "IRT"}
        and left_currency == right_currency
        and left.price.price_kind == "asking"
        and right.price.price_kind == "asking"
    )
    return {
        "match_id": hashlib.sha256(pair_seed.encode("utf-8")).hexdigest(),
        "left_observation_id": left.observation_id,
        "right_observation_id": right.observation_id,
        "left_source": left.source.value,
        "right_source": right.source.value,
        "left_title": left_title,
        "right_title": right_title,
        "similarity_score": score,
        "token_containment": round(containment, 4),
        "token_jaccard": round(jaccard, 4),
        "conflicts": conflicts,
        "status": status,
        "auto_merged": False,
        "identity_match_candidate": identity_candidate,
        "price_comparison_allowed": comparable_price_units,
        "limitations": [
            "Candidate match only; no source records are merged.",
            "A high-confidence text match is not proof of identical SKU or packaging.",
            "Price comparison additionally requires verified currency, sale unit, and compatible package specifications.",
        ],
    }


def match_across_sources(
    observations: Iterable[MarketObservation],
    *,
    include_non_matches: bool = False,
) -> list[dict]:
    """Return deterministic cross-source pair suggestions; never auto-cluster."""
    rows = list(observations)
    results = []
    for left, right in itertools.combinations(rows, 2):
        if left.source == right.source:
            continue
        result = compare_product_pair(left, right)
        if include_non_matches or result["status"] not in {
            "no_match", "insufficient_identity", "rejected_conflict"
        }:
            results.append(result)
    return sorted(results, key=lambda item: (
        item["status"] != "high_confidence_candidate",
        -item["similarity_score"],
        item["left_observation_id"],
        item["right_observation_id"],
    ))
