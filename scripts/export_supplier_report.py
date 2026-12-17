"""Offline Persian Excel exporter for MEVERD supplier rankings."""
from __future__ import annotations
import argparse, json, re
from collections import OrderedDict
from pathlib import Path
from typing import Any

WEIGHTS = (0.35, 0.20, 0.20, 0.15, 0.10)
CRITERIA = ("قیمت قابل مقایسه", "موجودی / ظرفیت تأمین", "اعتبار فروشنده", "حمل و شرایط فروش", "شفافیت شواهد")

def _txt(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""

def load_observations(path: str | Path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list): return "", [x for x in data if isinstance(x, dict)]
    if not isinstance(data, dict) or not isinstance(data.get("observations"), list):
        raise ValueError("input_must_be_observation_array_or_report_with_observations")
    return _txt(data.get("query")), [x for x in data["observations"] if isinstance(x, dict)]


_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

_MASS_RE = re.compile(r"(?<![0-9])([0-9]+(?:[.,][0-9]+)?)\s*(کیلوگرم|کیلو|گرم|kg|g)(?![a-z])")
_MULTIPACK_RE = re.compile(r"(?:\b[0-9]+\s*(?:عدد|عددی|بسته|پک)|(?:بسته|پک|کارتن)\s*[0-9]+\s*(?:عدد|عددی|تایی|بسته)|چندتایی|دوتایی|سه\s*تایی)", re.IGNORECASE)

def _mass_matches(title: str):
    text = (title or "").translate(_DIGITS).casefold()
    matches = []
    for match in _MASS_RE.finditer(text):
        quantity = float(match.group(1).replace(",", "."))
        unit = match.group(2)
        kg = quantity if unit in ("کیلوگرم", "کیلو", "kg") else quantity / 1000.0
        if quantity > 0:
            matches.append(kg)
    return matches

def _sale_format(product: dict, title: str) -> str:
    text = (title or "").translate(_DIGITS).casefold()
    if any(token in text for token in ("فله", "به صورت فله", "عمده کیلویی", "کیلویی فله", "هر کیلو", "هرکیلو", "کیلویی")):
        return "فله"
    if any(token in text for token in ("بسته", "پاکت", "قوطی", "پک", "کارتن", "جعبه")):
        return "بسته‌بندی"
    if _mass_matches(text) or product.get("package_quantity") not in (None, ""):
        return "بسته‌بندی"
    if re.search(r"(?<![0-9])[0-9]+(?:[.,][0-9]+)?\s*(?:لیتر|میلی\s*لیتر|l|ml|متر|سانتی\s*متر|میلی\s*متر|mm|cm|m|عدد|عددی|قطعه|رول|تایی)", text, re.I):
        return "بسته‌بندی"
    return "نامشخص"

_QUANTITY_PATTERNS = [
    ("mass", re.compile(r"(?<![0-9])([0-9]+(?:[.,][0-9]+)?)\s*(کیلوگرم|کیلو|گرم|kg|g)(?![a-z])", re.I)),
    ("volume", re.compile(r"(?<![0-9])([0-9]+(?:[.,][0-9]+)?)\s*(لیتر|میلی\s*لیتر|میلیلیتر|l|ml)(?![a-z])", re.I)),
    ("length", re.compile(r"(?<![0-9])([0-9]+(?:[.,][0-9]+)?)\s*(متر|سانتی\s*متر|سانتیمتر|میلی\s*متر|mm|cm|m)(?![a-z])", re.I)),
    ("count", re.compile(r"(?<![0-9])([0-9]+)\s*(عدد|عددی|قطعه|برگ|رول|حلقه|تایی)", re.I)),
]
_PACK_COUNT_RE = re.compile(r"(?:بسته|پک|کارتن|جعبه)\s*[0-9]+\s*(?:عدد|عددی|تایی)|[0-9]+\s*(?:عددی|تایی)\s*(?:بسته|پک|کارتن|جعبه)|(?:چندتایی|دوتایی|سه\s*تایی|چهارتایی|[0-9]+\s*[- ]?(?:packs?|pcs|pieces))", re.I)
_PACKAGING_WORDS = {"بسته", "بسته‌بندی", "پاکت", "قوطی", "پک", "کارتن", "جعبه", "فله", "عمده", "هر", "کیلو", "کیلویی", "گرمی", "گرم", "کیلوگرمی", "کیلوگرم", "میلی‌لیتر", "میلیلیتر", "لیتری", "متری", "سانتی‌متری", "عددی", "تایی", "لیتر", "میلی", "عدد", "قطعه", "برگ", "رول", "حلقه", "سانتی", "سانتیمتر", "متر", "میلی", "لیتر", "mm", "cm", "m", "l", "ml", "kg", "g"}

def _number(value):
    if isinstance(value, bool):
        return None
    try:
        return float(str(value).translate(_DIGITS).replace(",", "."))
    except (TypeError, ValueError):
        return None

def _quantity_evidence(product: dict, title: str) -> dict:
    """Extract sale quantity conservatively; never infer a unit from price alone."""
    text = (title or "").translate(_DIGITS).replace("ي", "ی").replace("ك", "ک").casefold()
    matches = []
    for dimension, pattern in _QUANTITY_PATTERNS:
        for m in pattern.finditer(text):
            n = _number(m.group(1))
            if n is None or n <= 0:
                continue
            unit = m.group(2).casefold().replace(" ", "")
            if dimension == "mass":
                base = n * (1000 if unit in ("کیلوگرم", "کیلو", "kg") else 1)
                base_unit = "g"
            elif dimension == "volume":
                base = n * (1000 if unit in ("لیتر", "l") else 1)
                base_unit = "ml"
            elif dimension == "length":
                base = n * (1000 if unit in ("متر", "m") else 10 if unit in ("سانتیمتر", "سانتی‌متر", "cm") else 1)
                base_unit = "mm"
            else:
                base, base_unit = n, "count"
            matches.append({"dimension": dimension, "quantity": round(base, 6), "base_unit": base_unit,
                            "raw_value": n, "raw_unit": m.group(2), "source": "title_explicit"})
    if not matches:
        qty = _number(product.get("package_quantity"))
        unit = str(product.get("package_unit") or product.get("sale_unit") or "").strip().casefold()
        units = {
            "kg": ("mass", 1000, "g"), "کیلو": ("mass", 1000, "g"), "کیلوگرم": ("mass", 1000, "g"),
            "g": ("mass", 1, "g"), "گرم": ("mass", 1, "g"),
            "l": ("volume", 1000, "ml"), "لیتر": ("volume", 1000, "ml"),
            "ml": ("volume", 1, "ml"), "میلی‌لیتر": ("volume", 1, "ml"), "میلیلیتر": ("volume", 1, "ml"),
            "m": ("length", 1000, "mm"), "متر": ("length", 1000, "mm"),
            "cm": ("length", 10, "mm"), "سانتی‌متر": ("length", 10, "mm"),
            "mm": ("length", 1, "mm"), "عدد": ("count", 1, "count"), "عدد": ("count", 1, "count"),
        }
        if qty and qty > 0 and unit in units:
            dim, factor, base_unit = units[unit]
            matches.append({"dimension": dim, "quantity": round(qty * factor, 6), "base_unit": base_unit,
                            "raw_value": qty, "raw_unit": unit, "source": "structured_package_fields"})
        elif _sale_format(product, title) == "فله":
            sale_unit = str(product.get("sale_unit") or "").strip().casefold()
            bulk_units = {"kg": ("mass", 1000, "g"), "کیلو": ("mass", 1000, "g"), "کیلوگرم": ("mass", 1000, "g"),
                          "g": ("mass", 1, "g"), "گرم": ("mass", 1, "g"),
                          "l": ("volume", 1000, "ml"), "لیتر": ("volume", 1000, "ml"),
                          "ml": ("volume", 1, "ml"), "m": ("length", 1000, "mm"), "متر": ("length", 1000, "mm")}
            if sale_unit in bulk_units:
                dim, factor, base_unit = bulk_units[sale_unit]
                matches.append({"dimension": dim, "quantity": float(factor), "base_unit": base_unit,
                                "raw_value": 1, "raw_unit": sale_unit, "source": "structured_sale_unit"})
            elif any(term in text for term in ("هر کیلو", "هرکیلو", "کیلویی")):
                matches.append({"dimension": "mass", "quantity": 1000.0, "base_unit": "g",
                                "raw_value": 1, "raw_unit": "کیلو", "source": "title_explicit_basis"})
    pack_count = bool(_PACK_COUNT_RE.search(text))
    dimensions = {m["dimension"] for m in matches}
    if len(matches) != 1 or len(dimensions) != 1 or pack_count:
        reason = "multiple_or_mixed_quantities" if matches else "quantity_not_found"
        if pack_count:
            reason = "multipack_count_ambiguous"
        return {"quantity": None, "dimension": None, "base_unit": None, "evidence_source": "ambiguous" if matches else "missing",
                "confidence": "low", "pack_count_ambiguous": pack_count, "quantity_issue": reason}
    m = matches[0]
    return {"quantity": m["quantity"], "dimension": m["dimension"], "base_unit": m["base_unit"],
            "evidence_source": m["source"], "confidence": "high", "pack_count_ambiguous": False,
            "quantity_issue": ""}

def _identity_key(title: str, product: dict | None = None) -> str:
    """Strict title fingerprint; remove only numbers proven to be sale quantities."""
    text = (title or "").translate(_DIGITS).replace("ي", "ی").replace("ك", "ک").casefold()
    quantity_spans = set()
    for _, pattern in _QUANTITY_PATTERNS:
        for match in pattern.finditer(text):
            quantity_spans.add(match.span(1))
    kept = []
    for match in re.finditer(r"[0-9]+(?:[.,][0-9]+)?|[a-z]+|[آ-ی]+", text):
        token = match.group(0)
        if token in _PACKAGING_WORDS:
            continue
        if _number(token) is not None and match.span() in quantity_spans:
            continue
        kept.append(token)
    structured = []
    for key in ("brand", "variant", "grade", "flavor", "flavour", "condition", "material", "model", "specification", "product_type"):
        value = (product or {}).get(key)
        if value is not None and str(value).strip():
            structured.append(str(value).strip().casefold())
    return " ".join(kept + structured)

def _comparison_fields(product: dict, price: dict, title: str, sale_format: str, profile: dict | None = None) -> dict:
    quantity = _quantity_evidence(product, title)
    profile = profile or {}
    allowed_dimensions = profile.get("allowed_dimensions", ["mass", "volume", "length", "count"])
    amount = _number(price.get("amount"))
    currency = price.get("currency")
    price_kind = price.get("price_kind")
    identity = _identity_key(title, product)
    reasons = []
    if amount is None or amount <= 0: reasons.append("price_missing_or_nonpositive")
    if currency not in profile.get("accepted_currencies", ["IRT", "IRR"]): reasons.append("currency_unknown")
    if price_kind != "asking": reasons.append("price_basis_not_asking")
    if sale_format == "نامشخص": reasons.append("sale_format_unknown")
    if quantity["confidence"] != "high": reasons.append(quantity["quantity_issue"] or "quantity_unverified")
    if quantity["dimension"] and quantity["dimension"] not in allowed_dimensions: reasons.append("dimension_not_allowed_by_product_profile")
    if not identity: reasons.append("product_identity_insufficient")
    normalized = None
    if not reasons:
        normalized = round(amount / quantity["quantity"], 4)
    return {
        "quantity_value": quantity["quantity"], "quantity_dimension": quantity["dimension"],
        "quantity_base_unit": quantity["base_unit"], "quantity_evidence_source": quantity["evidence_source"],
        "quantity_confidence": quantity["confidence"], "quantity_issue": quantity["quantity_issue"],
        "pack_count_ambiguous": quantity["pack_count_ambiguous"],
        "normalized_price": normalized, "normalized_price_currency": currency if normalized is not None else None,
        "normalized_price_unit": f"per_{quantity['base_unit']}" if normalized is not None else None,
        "comparison_identity": identity,
        "comparison_group": "|".join((identity, quantity["dimension"] or "", quantity["base_unit"] or "",
                                      sale_format, str(currency or ""), str(price_kind or ""))) if not reasons else "",
        "comparison_eligible": not reasons, "comparison_block_reasons": ";".join(reasons),
        "price_comparison_scope": "قیمت اعلامی کالا؛ بدون حمل، تخفیف حجمی، مالیات و شروط حداقل سفارش",
    }

def _price_per_kg(product: dict, price: dict, title: str, sale_format: str):
    """Compatibility field; only returns a normalized mass price when all safeguards pass."""
    fields = _comparison_fields(product, price, title, sale_format)
    if fields["quantity_dimension"] != "mass" or not fields["comparison_eligible"]:
        return None, None
    return round(fields["normalized_price"] * 1000, 2), fields["normalized_price_currency"]

def _relevance(query: str, title: str) -> tuple[float, str]:
    """Classify lavashak searches into direct products, adjacent snacks, ingredients and off-topic results.

    This is a conservative title-only triage label. It never removes observations and
    never claims that an ingredient is a finished lavashak product.
    """
    import unicodedata

    def clean(value):
        value = (value or "").translate(_DIGITS).replace("ي", "ی").replace("ك", "ک")
        value = value.replace("\u200c", " ").casefold()
        value = "".join(ch for ch in unicodedata.normalize("NFKC", value)
                        if unicodedata.category(ch) != "Mn")
        return re.sub(r"\\s+", " ", value).strip()

    def tokens(value):
        return set(re.findall(r"[0-9a-zآ-ی]+", clean(value)))

    qtext, text = clean(query), clean(title)
    wanted, actual = tokens(query), tokens(title)
    if not wanted:
        return 0.0, "عبارت جست‌وجو نامشخص"

    if "لواشک" in qtext or "لواشکی" in qtext:
        # Keep compound/confectionery forms separate from plain lavashak listings.
        hybrid_terms = ("شکلات", "تافی", "ترشک")
        if "لواشکی" in actual or ("لواشک" in actual and any(term in text for term in hybrid_terms)):
            return 0.80, "محصول لواشکی/ترکیبی"
        if "لواشک" in actual:
            return 1.0, "مرتبط مستقیم"

        # Sour snacks and traditional sour preparations are adjacent products,
        # not direct lavashak matches.
        if any(term in text for term in ("ترشک", "قره قروت", "قره قورت", "قره‌قروت")):
            return 0.65, "محصول مجاور"
        if ("تمر" in actual and any(term in text for term in ("آلبالو", "زغال", "چند", "سسی"))):
            return 0.60, "محصول مجاور"
        if any(term in text for term in ("تمر هندی", "تمرهندی", "تمبر هندی", "تمبرهندی", "رب تمر")):
            return 0.45, "چاشنی/محصول مجاور"

        # Normalize the spaced spelling of زردآلو before testing plum tokens.
        fruit_text = text.replace("زرد آلو", "زردآلو")
        fruit_tokens = tokens(fruit_text)
        if any(term in fruit_tokens for term in ("آلو", "آلوچه", "الو", "آاو")) or "آلوجنگلی" in fruit_text:
            return 0.40, "ماده اولیه احتمالی"
        if any(term in fruit_tokens for term in ("آلبالو", "گیلاس", "زغال", "اخته", "زرشک")):
            return 0.40, "ماده اولیه احتمالی"
        if any(term in fruit_tokens for term in ("زردآلو", "قیسی", "قیصی", "برگه", "هلو", "توت", "فرنگی", "عناب", "انبه")) or "میوه خشک" in fruit_text:
            return 0.35, "ماده اولیه احتمالی"
        if any(term in fruit_tokens for term in ("تافی", "شکلات", "آبنبات", "بستنی", "حبه")):
            return 0.05, "نامرتبط"
        return 0.15, "بازبینی انسانی"

    score = round(len(wanted & actual) / len(wanted), 4)
    status = "مرتبط مستقیم" if score >= 0.75 else "نیازمند بررسی" if score >= 0.5 else "نامرتبط"
    return score, status


def _evidence_quality(row: dict) -> int:
    """Evidence completeness score, not a commercial seller-quality score."""
    score = 0
    score += 20 if row.get("url") else 0
    score += 15 if row.get("seller_id") else 0
    score += 15 if row.get("product") else 0
    score += 10 if row.get("observed") else 0
    amount = row.get("amount")
    valid_amount = isinstance(amount, (int, float)) and not isinstance(amount, bool) and amount >= 0
    known_unit = row.get("unit") not in ("", "نامشخص", "unknown", "unknown_needs_manual_confirmation")
    score += 15 if valid_amount and row.get("currency") in ("IRT", "IRR") and known_unit else 0
    score += 10 if row.get("availability") in ("available", "unavailable") else 0
    score += 5 if row.get("rating") or row.get("reviews") else 0
    score += 5 if row.get("shipping") or row.get("minimum") or row.get("delivery") or row.get("terms") else 0
    score += 5 if row.get("observation_id") else 0
    if row.get("seller_price_unreliable") is True:
        score -= 10
    return max(0, min(100, score))


def _coverage_label(score: int) -> str:
    return "شواهد نسبتاً کامل" if score >= 80 else "شواهد متوسط" if score >= 50 else "شواهد ناکافی"


def collect_supplier_rows(observations, query="", profile=None):
    offers, latest = [], OrderedDict()
    for item in observations:
        seller = item.get("seller")
        if not isinstance(seller, dict): continue
        source_seller_id = seller.get("id") or seller.get("identifier")
        sid = source_seller_id or seller.get("name")
        if sid is None or not str(sid).strip(): continue
        product = item.get("product") if isinstance(item.get("product"), dict) else {}
        raw = item.get("raw") if isinstance(item.get("raw"), dict) else {}
        price = item.get("price") if isinstance(item.get("price"), dict) else {}
        row = {
            "product": _txt(product.get("title")), "seller_format": _sale_format(product, _txt(product.get("title"))), "seller": _txt(seller.get("name")),
            "seller_id": str(sid).strip(),
            "seller_identity_basis": "source_seller_id" if source_seller_id is not None and str(source_seller_id).strip() else "name_only_unverified",
            "seller_city": _txt(seller.get("city")),
            "seller_price_unreliable": seller.get("price_unreliable"),
            "record_type": _txt(item.get("record_type")),
            "reported_offer_count": product.get("seller_offer_count_reported"),
            "source": _txt(item.get("source")),
            "record_id": _txt(item.get("source_record_id")), "url": _txt(item.get("source_url")) or _txt(raw.get("url")) or _txt(raw.get("web_client_absolute_url")),
            "amount": price.get("amount") if price.get("amount") is not None else product.get("source_price_raw"),
            "price_per_kg": _price_per_kg(product, price, _txt(product.get("title")), _sale_format(product, _txt(product.get("title"))))[0],
            "price_per_kg_currency": _price_per_kg(product, price, _txt(product.get("title")), _sale_format(product, _txt(product.get("title"))))[1],
            "currency": _txt(price.get("currency")) or _txt(product.get("source_price_currency_status")) or "نامشخص", "price_kind": _txt(price.get("price_kind")) or "نامشخص",
            "unit": _txt(product.get("sale_unit")) or _txt(product.get("source_price_unit_status")) or "نامشخص",
            "package": str(product.get("package_quantity") or ""),
            "availability": _txt(item.get("availability")) or "unknown",
            "shipping": str(raw.get("shipping_cost") or raw.get("delivery_fee") or ""),
            "minimum": str(raw.get("minimum_order") or raw.get("min_order") or ""),
            "delivery": str(raw.get("delivery_time") or raw.get("shipping_time") or ""),
            "terms": str(raw.get("payment_terms") or raw.get("return_policy") or ""),
            "rating": str(seller.get("rating") or raw.get("rating") or ""),
            "reviews": str(seller.get("review_count") or raw.get("review_count") or ""),
            "observed": _txt(item.get("observed_at")), "observation_id": _txt(item.get("observation_id")),
            "issues": "; ".join(str(x) for x in (item.get("quality") or {}).get("issues", []))
                if isinstance(item.get("quality"), dict) else "",
        }
        row.update(_comparison_fields(product, price, row["product"], row["seller_format"], profile))
        if row.get("comparison_group"):
            row["comparison_group"] = row["comparison_group"] + "|" + row["source"].casefold()
        if row.get("seller_price_unreliable") is True:
            row["comparison_eligible"] = False
            row["comparison_block_reasons"] = ";".join(filter(None, [row.get("comparison_block_reasons"), "seller_price_marked_unreliable"]))
        row["price_per_kg"] = round(row["normalized_price"] * 1000, 2) if row["normalized_price"] is not None and row["quantity_dimension"] == "mass" else None
        row["price_per_kg_currency"] = row["normalized_price_currency"] if row["price_per_kg"] is not None else None
        row["relevance_score"], row["relevance_status"] = _relevance(query, row["product"])
        row["evidence_quality_score"] = _evidence_quality(row)
        row["evidence_coverage"] = _coverage_label(row["evidence_quality_score"])
        offers.append(row)
        key = (row["product"].casefold(), row["source"].casefold(), row["seller_id"].casefold(), row["seller_format"])
        if key not in latest or row["observed"] > latest[key]["observed"]: latest[key] = row
    group_sellers = {}
    for row in offers:
        group = row.get("comparison_group")
        if group and row.get("normalized_price") is not None and row.get("comparison_eligible"):
            group_sellers.setdefault(group, set()).add(row["seller_id"])
    for row in offers:
        peers = len(group_sellers.get(row.get("comparison_group"), set())) if row.get("comparison_group") else 0
        row["comparison_peer_count"] = peers
        row["comparison_eligible"] = bool(row.get("comparison_eligible") and peers >= 2)
        if row.get("normalized_price") is not None and peers < 2:
            row["comparison_block_reasons"] = ";".join(filter(None, [row.get("comparison_block_reasons"), "no_same_group_peer"]))
    latest = OrderedDict()
    for row in offers:
        key = (row["product"].casefold(), row["source"].casefold(), row["seller_id"].casefold(), row["seller_format"])
        if key not in latest or row["observed"] > latest[key]["observed"]:
            latest[key] = row
    return offers, list(latest.values())

def build_workbook(input_path, output_path, profile_path=None):
    try:
        from openpyxl import Workbook
        from openpyxl.comments import Comment
        from openpyxl.formatting.rule import ColorScaleRule
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.worksheet.datavalidation import DataValidation
    except ImportError as exc:
        raise RuntimeError('Install optional dependency: pip install -e ".[reports]"') from exc
    query, observations = load_observations(input_path)
    profile = {}
    if profile_path:
        profile_data = json.loads(Path(profile_path).read_text(encoding="utf-8"))
        profile = profile_data.get("default", profile_data) if isinstance(profile_data, dict) else {}
    offer_rows, rank_rows = collect_supplier_rows(observations, query, profile)
    wb = Workbook()
    guide=wb.active; guide.title="راهنما"
    rank=wb.create_sheet("رتبه‌بندی فروشندگان")
    offers=wb.create_sheet("پیشنهادهای فروش")
    weights=wb.create_sheet("وزن‌ها")
    history=wb.create_sheet("تاریخچه قیمت و موجودی")
    navy, blue, pale = "17365D", "1F4E78", "D9EAF7"

    def setup(ws, widths):
        ws.sheet_view.rightToLeft=True; ws.sheet_view.showGridLines=False; ws.freeze_panes="A2"; ws.sheet_view.zoomScale=85
        for col,width in widths.items(): ws.column_dimensions[col].width=width
    def header(ws, labels):
        ws.append(labels); ws.row_dimensions[1].height=40
        for c in ws[1]:
            c.font=Font(name="Arial",bold=True,color="FFFFFF",size=10); c.fill=PatternFill("solid",fgColor=navy)
            c.alignment=Alignment(horizontal="center",vertical="center",wrap_text=True)
    def style(ws):
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.font=Font(name="Arial",size=9); c.alignment=Alignment(vertical="top",wrap_text=True)
                c.border=Border(bottom=Side(style="hair",color="E7E6E6"))

    setup(guide,{"A":28,"B":105})
    guide.merge_cells("A1:B1"); guide["A1"]="گزارش ارزیابی و رتبه‌بندی فروشندگان MEVERD"
    guide["A1"].font=Font(name="Arial",size=14,bold=True,color="FFFFFF"); guide["A1"].fill=PatternFill("solid",fgColor=navy)
    guide["A1"].alignment=Alignment(horizontal="center",vertical="center")
    guide.append(["موضوع","توضیح"])
    for c in guide[2]: c.font=Font(name="Arial",bold=True,color="FFFFFF"); c.fill=PatternFill("solid",fgColor=blue)
    for row in [
        ["هدف","پیدا کردن بهترین فروشندگان هر محصول بر اساس شواهد واقعی پیشنهاد فروش؛ نه صرفاً ارزان‌ترین قیمت یا تخمین تقاضا."],
        ["ورودی",f"{Path(input_path).name} | عبارت جست‌وجو: {query or 'ثبت نشده'}"],
        ["مقیاس","۰ فاقد شواهد/نامطلوب، ۱ ضعیف، ۲ پایین، ۳ متوسط، ۴ خوب، ۵ بسیار خوب؛ بدون مدرک امتیاز ندهید."],
        ["قفل رتبه‌بندی","امتیاز و رتبه فقط پس از تکمیل هر پنج معیار و انتخاب وضعیت «تأییدشده» محاسبه می‌شود."],
        ["وزن‌ها","پیشنهاد قابل ویرایش: قیمت ۳۵٪، موجودی ۲۰٪، اعتبار ۲۰٪، حمل/شرایط ۱۵٪، شفافیت ۱۰٪؛ هنوز سیاست نهایی شرکت نیست."],
        ["هویت فروشنده","فروشنده‌ها فقط در محدوده همان منبع یکتا می‌شوند؛ نام مشابه بین منابع خودکار ادغام نمی‌شود."],
        ["اولویت بررسی","امتیاز کیفیت شواهد فقط کامل‌بودن اطلاعات را می‌سنجد؛ رتبه بهترین فروشنده یا تضمین اعتبار تجاری نیست."],
        ["محدودیت","آگهی، موجودی اعلامی یا امتیاز فروشگاه اثبات معامله، کیفیت فیزیکی یا ظرفیت پایدار نیست."],
        ["تاریخچه","این برگه فقط مشاهدات موجود در ورودی را نشان می‌دهد؛ روند زمانی نیازمند ورودی چند نوبت جمع‌آوری است."],
    ]: guide.append(row)
    style(guide)

    setup(weights,{"A":30,"B":16,"C":85}); header(weights,["معیار","وزن","روش ارزیابی"])
    desc=["قیمت فقط بین پیشنهادهای هم‌ارز همان کالا، ارز، واحد و تعداد بسته.",
          "موجودی/ظرفیت مستند؛ داده نامعلوم امتیاز مثبت نمی‌گیرد.",
          "سابقه و بازخورد معتبر؛ تعداد آگهی به‌تنهایی اعتبار نیست.",
          "هزینه و زمان ارسال، حداقل سفارش، پرداخت و مرجوعی.",
          "کامل بودن لینک منبع، زمان مشاهده و جزئیات قابل بررسی."]
    for name,w,d in zip(CRITERIA,WEIGHTS,desc): weights.append([name,w,d])
    weights.append(["جمع وزن‌ها","=SUM(B2:B6)","مجموع باید ۱۰۰٪ باشد."])
    style(weights)
    for r in range(2,7): weights.cell(r,2).number_format="0%"
    weights["B7"].number_format="0%"
    for c in weights[7]: c.fill=PatternFill("solid",fgColor=pale)

    setup(rank,{"A":24,"B":13,"C":22,"D":21,"E":18,"F":28,"G":35,"H":16,"I":17,"J":16,"K":19,"L":17,"M":17,"N":22,"O":24,"P":40,"Q":16,"R":18,"S":20,"T":20,"U":20})
    header(rank,["نام محصول","منبع","نام فروشنده","شناسه فروشنده در منبع","شهر فروشنده","شناسه مشاهده","لینک منبع",
      "امتیاز قیمت ۰-۵","امتیاز موجودی ۰-۵","امتیاز اعتبار ۰-۵","امتیاز حمل/شرایط ۰-۵","امتیاز شفافیت ۰-۵",
      "امتیاز نهایی /۱۰۰","رتبه در محصول و منبع","وضعیت راستی‌آزمایی","شکاف شواهد","نوع عرضه","امتیاز کیفیت شواهد /۱۰۰","اولویت بررسی شواهد","پوشش شواهد","ارتباط با جست‌وجو"])
    end=max(2,len(rank_rows)+1)
    for i,x in enumerate(rank_rows,start=2):
        rank.append([x["product"],x["source"],x["seller"],x["seller_id"],x["seller_city"],x["observation_id"],x["url"],
          None,None,None,None,None,None,None,"نیازمند راستی‌آزمایی",x["issues"],x["seller_format"],
          x["evidence_quality_score"],None,x["evidence_coverage"],x["relevance_status"]])
        rank.cell(i,19, f'=1+COUNTIFS($A$2:$A{end},A{i},$B$2:$B{end},B{i},$Q$2:$Q{end},Q{i},$R$2:$R{end},">"&R{i})')
        rank.cell(i,13, f'''=IF(OR(A{i}="",C{i}="",O{i}<>"تأییدشده",COUNT(H{i}:L{i})<>5),"",ROUND((H{i}*'وزن‌ها'!$B$2+I{i}*'وزن‌ها'!$B$3+J{i}*'وزن‌ها'!$B$4+K{i}*'وزن‌ها'!$B$5+L{i}*'وزن‌ها'!$B$6)/5*100,1))''')
        rank.cell(i,14, f'=IF(M{i}="","",1+COUNTIFS($A$2:$A{end},A{i},$B$2:$B{end},B{i},$Q$2:$Q{end},Q{i},$M$2:$M{end},">"&M{i}))')
    style(rank); rank.auto_filter.ref=f"A1:U{max(1,len(rank_rows)+1)}"
    rank.conditional_formatting.add(f"M2:M{end}",ColorScaleRule(start_type="num",start_value=0,start_color="F8696B",mid_type="num",mid_value=60,mid_color="FFEB84",end_type="num",end_value=100,end_color="63BE7B"))
    dv=DataValidation(type="decimal",operator="between",formula1="0",formula2="5",allow_blank=True)
    rank.add_data_validation(dv); dv.add(f"H2:L{end}")
    status=DataValidation(type="list",formula1='"تأییدشده,نیازمند راستی‌آزمایی,ردشده,اطلاعات ناکافی"',allow_blank=True)
    rank.add_data_validation(status); status.add(f"O2:O{end}")
    rank["M1"].comment=Comment("بدون تکمیل هر پنج معیار و تأیید وضعیت، رتبه محاسبه نمی‌شود.","MEVERD")

    setup(offers,{"A":23,"B":22,"C":20,"D":18,"E":13,"F":17,"G":24,"H":34,"I":15,"J":24,"K":15,"L":24,"M":14,"N":17,"O":15,"P":15,"Q":16,"R":26,"S":17,"T":14,"U":18,"V":21,"W":28,"X":28,"Y":38,"Z":16,"AA":22,"AB":16,"AC":16,"AD":22,"AE":18,"AF":14,"AG":14,"AH":24,"AI":16,"AJ":16,"AK":20,"AL":14,"AM":42,"AN":18,"AO":20,"AP":34,"AQ":54})
    header(offers,["محصول","فروشنده","شناسه فروشنده","شهر فروشنده","منبع","نوع رکورد","شناسه پیشنهاد","لینک","قیمت خام","ارز / وضعیت ارز","نوع قیمت","واحد / وضعیت واحد","تعداد بسته","موجودی","هزینه ارسال","حداقل سفارش","زمان تحویل","شرایط پرداخت/مرجوعی","امتیاز خام فروشنده","تعداد بازخورد","قیمت غیرقابل اتکا؟","تعداد پیشنهاد اعلامی","زمان مشاهده","شناسه مشاهده","هشدار داده","نوع عرضه","قیمت معادل هر کیلو","ارز قیمت هر کیلو","امتیاز ارتباط","وضعیت ارتباط","مقدار فروش نرمال‌شده","بعد مقدار","واحد پایه","منبع استخراج مقدار","اطمینان مقدار","ابهام تعداد بسته","قیمت به ازای واحد پایه","ارز نرمال‌شده","گروه مقایسه","تعداد همتای قابل مقایسه","مجاز برای مقایسه قیمت؟","علت منع مقایسه","دامنه قیمت نرمال‌شده"])
    for x in offer_rows:
        offers.append([x["product"],x["seller"],x["seller_id"],x["seller_city"],x["source"],x["record_type"],x["record_id"],x["url"],x["amount"],x["currency"],x["price_kind"],x["unit"],x["package"],x["availability"],x["shipping"],x["minimum"],x["delivery"],x["terms"],x["rating"],x["reviews"],x["seller_price_unreliable"],x["reported_offer_count"],x["observed"],x["observation_id"],x["issues"],x["seller_format"],x["price_per_kg"],x["price_per_kg_currency"],x["relevance_score"],x["relevance_status"],x["quantity_value"],x["quantity_dimension"],x["quantity_base_unit"],x["quantity_evidence_source"],x["quantity_confidence"],x["pack_count_ambiguous"],x["normalized_price"],x["normalized_price_currency"],x["comparison_group"],x["comparison_peer_count"],x["comparison_eligible"],x["comparison_block_reasons"],x["price_comparison_scope"]])
    style(offers); offers.auto_filter.ref=f"A1:AQ{max(1,len(offer_rows)+1)}"

    setup(history,{"A":23,"B":22,"C":20,"D":13,"E":15,"F":12,"G":17,"H":21,"I":28,"J":34,"K":38})
    header(history,["محصول","فروشنده","شناسه فروشنده","منبع","قیمت خام","ارز","موجودی","زمان مشاهده","شناسه مشاهده","لینک منبع","هشدار"])
    for x in sorted(offer_rows,key=lambda v:(v["product"],v["source"],v["seller_id"],v["observed"])):
        history.append([x["product"],x["seller"],x["seller_id"],x["source"],x["amount"],x["currency"],x["availability"],x["observed"],x["observation_id"],x["url"],x["issues"]])
    style(history); history.auto_filter.ref=f"A1:K{max(1,len(offer_rows)+1)}"
    for ws in wb.worksheets:
        ws.sheet_properties.pageSetUpPr.fitToPage=True; ws.page_setup.fitToWidth=1; ws.page_setup.fitToHeight=0; ws.page_setup.orientation="landscape"
    out=Path(output_path); out.parent.mkdir(parents=True,exist_ok=True); wb.save(out)
    return {"observations":len(observations),"seller_offers":len(offer_rows),"rankable_seller_rows":len(rank_rows),"evidence_scored_rows":len(rank_rows),"relevance_labeled_rows":len(offer_rows)}

def main(argv=None):
    p=argparse.ArgumentParser(description="Export MEVERD supplier report to Persian Excel.")
    p.add_argument("--input",required=True); p.add_argument("--output",default="supplier-ranking-report.xlsx")
    a=p.parse_args(argv)
    print(json.dumps({"output":a.output,**build_workbook(a.input,a.output)},ensure_ascii=False,indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
