"""Evidence-preserving product identity extraction and SKU review suggestions.

This module proposes identity links; it never confirms, merges, or rewrites source records.
"""
from __future__ import annotations
import hashlib
import json
import re
from typing import Any
from .models import MarketObservation
from .normalize import normalize_title

_FAMILY_RULES = (
    ("adhesive_tape_wide", ("چسب پهن", "چسب نواری", "نوارچسب")),
    ("masking_tape", ("چسب کاغذی", "چسب نقاشی")),
    ("electrical_tape", ("چسب برق",)),
    ("packing_stretch_film", ("سلفون استرچ", "فیلم استرچ", "استرچ")),
    ("trash_bag", ("کیسه زباله", "نایلون زباله")),
    ("gloves", ("دستکش",)),
    ("paper_towel", ("دستمال حوله", "حوله کاغذی")),
)
_UNIT_MAP = {
    "سانتی متر":"cm", "سانتیمتر":"cm", "سانتی‌متر":"cm", "سانتی":"cm", "سانت":"cm", "cm":"cm",
    "میلی متر":"mm", "میلیمتر":"mm", "میلی‌متر":"mm", "میلی":"mm", "mm":"mm",
    "متر":"m", "متری":"m", "m":"m", "یارد":"yd", "یاردی":"yd", "yard":"yd", "yards":"yd", "yd":"yd",
    "گرم":"g", "گرمی":"g", "g":"g", "کیلوگرم":"kg", "کیلو":"kg", "kg":"kg",
    "میلی لیتر":"ml", "میلی‌لیتر":"ml", "ml":"ml", "لیتر":"l", "لیتری":"l", "l":"l",
}
_UNIT_PATTERN = "|".join(sorted((re.escape(k) for k in _UNIT_MAP), key=len, reverse=True))
_DIMENSION_RE = re.compile(r"(?<![\w])([0-9]+(?:\.[0-9]+)?)\s*(" + _UNIT_PATTERN + r")(?![\w])", re.I)
_PACK_RE = re.compile(
    r"(?:بسته|پک|کارتن|جعبه)\s*(?:ی|‌ی)?\s*([0-9]+)\s*(?:عدد|تایی|حلقه|رول|برگ|دستگاه|قطعه)?"
    r"|([0-9]+)\s*(?:عدد|تایی|حلقه|رول|برگ|قطعه)\s*(?:در\s*بسته|در\s*کارتن)?"
    r"|\b([0-9]+)\s*(?:pcs|pieces|pack)\b", re.I)
_VARIANTS = ("شفاف", "مات", "بی‌رنگ", "رنگی", "ضخیم", "نازک", "ضدآب", "بی‌صدا", "صداگیر", "استریل", "غیراستریل")
_BRAND_LABEL_RE = re.compile(r"(?:برند|brand)\s*[:：]?\s*([\wآ-ی-]+)", re.I)
_MODEL_LABEL_RE = re.compile(r"(?:مدل|model)\s*[:：#-]?\s*([\wآ-ی.-]+)", re.I)

def _clean(value: Any) -> str | None:
    if value is None: return None
    value = normalize_title(str(value)).strip(" -_")
    return value or None

def _metadata(product: dict, keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = _clean(product.get(key))
        if value: return value
    return None

def _family(title: str) -> str | None:
    for family, phrases in _FAMILY_RULES:
        if any(normalize_title(p) in title for p in phrases): return family
    return None

def _dimensions(title: str) -> list[dict[str, str]]:
    result = []
    for number, unit in _DIMENSION_RE.findall(title):
        canonical = _UNIT_MAP.get(normalize_title(unit), normalize_title(unit))
        value = str(float(number)).rstrip("0").rstrip(".") if "." in number else str(int(number))
        item = {"value": value, "unit": canonical}
        if item not in result: result.append(item)
    return result

def _package(title: str, product: dict) -> dict[str, str] | None:
    quantity = _metadata(product, ("package_quantity", "pack_quantity", "quantity_per_pack"))
    unit = _metadata(product, ("sale_unit", "package_unit"))
    if quantity and unit: return {"quantity": quantity, "unit": unit}
    match = _PACK_RE.search(title)
    if not match: return None
    raw = next((part for part in match.groups() if part), None)
    if raw is None: return None
    text = match.group(0).casefold()
    package_unit = "roll" if ("رول" in text or "حلقه" in text) else "sheet" if "برگ" in text else "piece" if "قطعه" in text else "count"
    return {"quantity": str(int(raw)), "unit": package_unit}

def extract_sku_identity(observation: MarketObservation) -> dict:
    """Extract explicit identity attributes; missing values stay null."""
    product = observation.product or {}
    raw_title = product.get("title")
    title = normalize_title(raw_title) if isinstance(raw_title, str) else ""
    brand = _metadata(product, ("brand", "manufacturer", "brand_name"))
    if brand is None:
        match = _BRAND_LABEL_RE.search(title)
        brand = _clean(match.group(1)) if match else None
    model = _metadata(product, ("model", "model_number", "sku", "mpn"))
    if model is None:
        match = _MODEL_LABEL_RE.search(title)
        model = _clean(match.group(1)) if match else None
    dimensions, family, package = _dimensions(title), _family(title), _package(title, product)
    variants = sorted({v for v in _VARIANTS if normalize_title(v) in title})
    missing = [k for k, v in (("product_family",family),("brand",brand),("model",model),("dimensions",dimensions or None),("package",package)) if v is None]
    brand_meta = _metadata(product, ("brand","manufacturer","brand_name"))
    model_meta = _metadata(product, ("model","model_number","sku","mpn"))
    return {
        "observation_id": observation.observation_id, "source": observation.source.value,
        "source_record_id": observation.source_record_id, "source_url": observation.source_url,
        "observed_at": observation.observed_at.isoformat(), "product_family": family,
        "brand": brand, "model": model, "dimensions": dimensions, "package": package,
        "variants": variants, "missing_attributes": missing,
        "evidence": {"title": raw_title if isinstance(raw_title,str) else None,
            "brand_source": "product_metadata" if brand_meta else "explicit_title_label" if brand else None,
            "model_source": "product_metadata" if model_meta else "explicit_title_label" if model else None},
        "source_observation_immutable": True,
    }

def compare_sku_identity(left: MarketObservation, right: MarketObservation) -> dict:
    """Return a review suggestion with explicit conflicts and missing evidence."""
    a, b = extract_sku_identity(left), extract_sku_identity(right)
    conflicts, compared = [], []
    for key in ("product_family","brand","model","dimensions","package"):
        av, bv = a[key], b[key]
        if av is not None and bv is not None:
            compared.append(key)
            if av != bv: conflicts.append(key + "_conflict")
    # An absent variant is unknown, not evidence of a conflicting variant.
    if a["variants"] and b["variants"]:
        compared.append("variants")
        if set(a["variants"]) != set(b["variants"]):
            conflicts.append("variants_conflict")
    missing = [k for k in ("product_family","brand","model","dimensions","package") if a[k] is None or b[k] is None]
    if bool(a["variants"]) != bool(b["variants"]):
        missing.append("variants")
    same_source = left.source == right.source
    complete_equal = not conflicts and not missing and bool(compared)
    status = ("same_source_not_cross_market_candidate" if same_source else
        "rejected_conflict" if conflicts else
        "strong_sku_candidate_for_human_review" if complete_equal else "manual_review_required")
    seed = "|".join(sorted((left.observation_id,right.observation_id)))
    identities = [
        {k:a[k] for k in ("product_family","brand","model","dimensions","package","variants")},
        {k:b[k] for k in ("product_family","brand","model","dimensions","package","variants")},
    ]
    payload = sorted(identities, key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True))
    fingerprint = hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    return {
        "identity_link_id": hashlib.sha256(seed.encode()).hexdigest(),
        "identity_fingerprint": fingerprint if complete_equal else None,
        "left_observation_id": left.observation_id, "right_observation_id": right.observation_id,
        "left_identity": a, "right_identity": b, "compared_attributes": compared,
        "missing_attributes": missing, "conflicts": conflicts, "status": status,
        "review_state": "pending" if not same_source and status != "rejected_conflict" else "not_applicable",
        "human_confirmation_required": True, "auto_confirmed": False, "source_records_merged": False,
        "limitations": ["Attributes use explicit title and product metadata only.",
            "A strong candidate is not a confirmed SKU; a reviewer must inspect original evidence.",
            "Unrecognized brands, models, units, and package formats remain unknown."]
    }
