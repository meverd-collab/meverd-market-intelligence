"""Deterministic, evidence-gated market price statistics.

The engine consumes the supplier rows prepared by the existing exporter. It
keeps marketplace sources and bulk/packaged offers separate, and never
converts currencies or guesses missing sale quantities.
"""
from __future__ import annotations

import math
from statistics import median, stdev
from typing import Any

_ALLOWED_CURRENCIES = {"IRT", "IRR"}
_ALLOWED_FORMATS = {"فله", "بسته‌بندی"}
_PEER_ONLY_BLOCKER = "no_same_group_peer"


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _quantile(values: list[float], probability: float) -> float | None:
    """Linear-interpolated inclusive quantile (position=(n-1)*p)."""
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def _display_unit(row: dict[str, Any]) -> tuple[float, str]:
    dimension = row.get("quantity_dimension")
    if dimension == "mass":
        return 1000.0, "per_kg"
    if dimension == "volume":
        return 1000.0, "per_liter"
    if dimension == "length":
        return 1000.0, "per_meter"
    return 1.0, "per_count"


def _blockers(row: dict[str, Any]) -> list[str]:
    value = row.get("comparison_block_reasons") or ""
    if isinstance(value, (list, tuple)):
        reasons = [str(x) for x in value if str(x)]
    else:
        reasons = [x.strip() for x in str(value).split(";") if x.strip()]
    return [reason for reason in reasons if reason != _PEER_ONLY_BLOCKER]


def _is_statistically_usable(row: dict[str, Any]) -> bool:
    price = _number(row.get("normalized_price"))
    return bool(
        row.get("comparison_group")
        and price is not None and price > 0
        and row.get("normalized_price_currency") in _ALLOWED_CURRENCIES
        and row.get("price_kind") == "asking"
        and row.get("seller_format") in _ALLOWED_FORMATS
        and row.get("seller_price_unreliable") is not True
        and row.get("quantity_confidence") == "high"
        and not _blockers(row)
    )


def _seller_key(row: dict[str, Any], index: int) -> tuple[str, str, str]:
    source = str(row.get("source") or "unknown").casefold()
    seller_id = str(row.get("seller_id") or "").strip()
    basis = row.get("seller_identity_basis", "source_seller_id")
    if seller_id:
        return source, "seller", seller_id.casefold()
    fallback = str(row.get("observation_id") or row.get("record_id") or index)
    return source, "observation", fallback


def _latest_per_seller(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    latest: dict[tuple[str, str, str], dict[str, Any]] = {}
    for index, row in enumerate(rows):
        key = _seller_key(row, index)
        previous = latest.get(key)
        current_time = str(row.get("observed") or "")
        previous_time = str(previous.get("observed") or "") if previous else ""
        if previous is None or current_time >= previous_time:
            latest[key] = row
    return list(latest.values())


def _distribution(values: list[float]) -> dict[str, Any]:
    if not values:
        return {
            "sample_count": 0, "minimum": None, "maximum": None, "mean": None,
            "median": None, "q1": None, "q3": None, "iqr": None,
            "standard_deviation": None, "mad": None,
        }
    q1 = _quantile(values, 0.25)
    q3 = _quantile(values, 0.75)
    med = float(median(values))
    deviations = [abs(value - med) for value in values]
    return {
        "sample_count": len(values),
        "minimum": min(values),
        "maximum": max(values),
        "mean": sum(values) / len(values),
        "median": med,
        "q1": q1,
        "q3": q3,
        "iqr": q3 - q1 if q1 is not None and q3 is not None else None,
        "standard_deviation": stdev(values) if len(values) >= 2 else None,
        "mad": float(median(deviations)),
    }


def analyze_supplier_rows(rows: list[dict[str, Any]], observations: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Analyze every product group independently, with and without IQR outliers."""
    groups: dict[str, list[dict[str, Any]]] = {}
    incomplete: list[dict[str, Any]] = []
    standardized: list[dict[str, Any]] = []

    for row in rows:
        multiplier, display_unit = _display_unit(row)
        base_price = _number(row.get("normalized_price"))
        normalized = dict(row)
        normalized["statistical_price"] = base_price * multiplier if base_price is not None else None
        normalized["statistical_price_unit"] = display_unit
        normalized["statistical_sample_eligible"] = _is_statistically_usable(row)
        standardized.append(normalized)

        blockers = _blockers(row)
        if row.get("seller_identity_basis") == "name_only_unverified":
            blockers.append("seller_identity_name_only_unverified")
        if not _is_statistically_usable(row):
            incomplete.append({
                "product": row.get("product", ""),
                "source": row.get("source", ""),
                "seller": row.get("seller", ""),
                "seller_id": row.get("seller_id", ""),
                "observation_id": row.get("observation_id", ""),
                "url": row.get("url", ""),
                "sale_format": row.get("seller_format", ""),
                "reasons": ";".join(blockers) or "not_statistically_usable",
            })
        elif row.get("seller_identity_basis") == "name_only_unverified":
            incomplete.append({
                "product": row.get("product", ""),
                "source": row.get("source", ""),
                "seller": row.get("seller", ""),
                "seller_id": row.get("seller_id", ""),
                "observation_id": row.get("observation_id", ""),
                "url": row.get("url", ""),
                "sale_format": row.get("seller_format", ""),
                "reasons": "seller_identity_name_only_unverified",
            })

        if _is_statistically_usable(row):
            groups.setdefault(str(row["comparison_group"]), []).append(row)

    # Keep observations without a seller row visible in the incomplete-data sheet.
    for index, item in enumerate(observations or []):
        seller = item.get("seller") if isinstance(item.get("seller"), dict) else {}
        seller_id = seller.get("id") or seller.get("identifier")
        seller_name = seller.get("name")
        if not seller_id and not seller_name:
            product = item.get("product") if isinstance(item.get("product"), dict) else {}
            price = item.get("price") if isinstance(item.get("price"), dict) else {}
            incomplete.append({
                "product": product.get("title", ""),
                "source": item.get("source", ""),
                "seller": "",
                "seller_id": "",
                "observation_id": item.get("observation_id", ""),
                "url": item.get("source_url", ""),
                "sale_format": "",
                "reasons": "seller_record_or_identity_missing",
            })
            standardized.append({
                "product": product.get("title", ""),
                "source": item.get("source", ""),
                "seller": "",
                "seller_id": "",
                "seller_identity_basis": "missing",
                "seller_format": "نامشخص",
                "amount": price.get("amount"),
                "currency": price.get("currency", "unknown"),
                "price_kind": price.get("price_kind", "unknown"),
                "quantity_value": None,
                "quantity_dimension": None,
                "quantity_base_unit": None,
                "normalized_price": None,
                "normalized_price_currency": None,
                "statistical_price": None,
                "statistical_price_unit": None,
                "comparison_group": "",
                "comparison_block_reasons": "seller_record_or_identity_missing",
                "observation_id": item.get("observation_id", ""),
                "url": item.get("source_url", ""),
                "statistical_sample_eligible": False,
            })

    group_summaries: list[dict[str, Any]] = []
    seller_comparison: list[dict[str, Any]] = []
    outliers: list[dict[str, Any]] = []

    for group_key, group_rows in sorted(groups.items()):
        samples = _latest_per_seller(group_rows)
        if not samples:
            continue
        first = samples[0]
        multiplier, display_unit = _display_unit(first)
        values = [float(_number(row["normalized_price"]) * multiplier) for row in samples]
        all_stats = _distribution(values)
        outlier_flags = [False] * len(samples)
        lower_fence = upper_fence = None
        if len(values) >= 4:
            q1, q3 = all_stats["q1"], all_stats["q3"]
            iqr = all_stats["iqr"]
            lower_fence = q1 - 1.5 * iqr
            upper_fence = q3 + 1.5 * iqr
            outlier_flags = [value < lower_fence or value > upper_fence for value in values]
        clean_values = [value for value, flagged in zip(values, outlier_flags) if not flagged]
        clean_stats = _distribution(clean_values)
        verified_sellers = {
            str(row.get("seller_id")).casefold()
            for row in samples
            if row.get("seller_id") and row.get("seller_identity_basis", "source_seller_id") == "source_seller_id"
        }
        name_only_sellers = {
            str(row.get("seller_id")).casefold()
            for row in samples
            if row.get("seller_id") and row.get("seller_identity_basis") == "name_only_unverified"
        }
        summary = {
            "comparison_group": group_key,
            "comparison_identity": first.get("comparison_identity", ""),
            "product": first.get("product", ""),
            "source": first.get("source", ""),
            "currency": first.get("normalized_price_currency", ""),
            "sale_format": first.get("seller_format", ""),
            "dimension": first.get("quantity_dimension", ""),
            "price_unit": display_unit,
            "verified_seller_count": len(verified_sellers),
            "name_only_seller_count": len(name_only_sellers),
            "offer_rows": len(group_rows),
            "deduplicated_price_samples": len(samples),
            "outlier_count": sum(outlier_flags),
            "outlier_method": "Tukey 1.5×IQR" if len(values) >= 4 else "not_applied_sample_below_4",
            "lower_fence": lower_fence,
            "upper_fence": upper_fence,
            "with_outliers": all_stats,
            "without_outliers": clean_stats,
        }
        group_summaries.append(summary)

        for row, value, flagged in zip(samples, values, outlier_flags):
            sample = {
                "product": row.get("product", ""),
                "source": row.get("source", ""),
                "seller": row.get("seller", ""),
                "seller_id": row.get("seller_id", ""),
                "seller_identity_basis": row.get("seller_identity_basis", "source_seller_id"),
                "sale_format": row.get("seller_format", ""),
                "currency": row.get("normalized_price_currency", ""),
                "price": value,
                "price_unit": display_unit,
                "observation_id": row.get("observation_id", ""),
                "observed": row.get("observed", ""),
                "url": row.get("url", ""),
                "comparison_group": group_key,
                "is_outlier": flagged,
                "lower_fence": lower_fence,
                "upper_fence": upper_fence,
            }
            seller_comparison.append(sample)
            if flagged:
                outliers.append(sample)

    return {
        "groups": group_summaries,
        "seller_comparison": seller_comparison,
        "outliers": outliers,
        "incomplete": incomplete,
        "standardized": standardized,
        "summary": {
            "input_seller_rows": len(rows),
            "statistical_groups": len(group_summaries),
            "statistical_price_samples": sum(x["deduplicated_price_samples"] for x in group_summaries),
            "outlier_samples": len(outliers),
            "incomplete_rows": len(incomplete),
            "bulk_groups": sum(x["sale_format"] == "فله" for x in group_summaries),
            "packaged_groups": sum(x["sale_format"] == "بسته‌بندی" for x in group_summaries),
        },
    }
