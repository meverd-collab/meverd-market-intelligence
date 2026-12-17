"""Create a multi-product statistical Excel report from a saved market report.

Offline only: this script reads a JSON file and sends no marketplace requests.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from meverd_market_intelligence.market_statistics import analyze_supplier_rows
from export_supplier_report import collect_supplier_rows, load_observations


def _stats_record(group: dict[str, Any], variant: str) -> list[Any]:
    stats = group[variant]
    return [
        group["product"], group["source"], group["sale_format"], group["currency"],
        group["price_unit"], group["verified_seller_count"], group["name_only_seller_count"],
        group["offer_rows"], group["deduplicated_price_samples"], stats["sample_count"],
        stats["minimum"], stats["maximum"], stats["mean"], stats["median"],
        stats["q1"], stats["q3"], stats["iqr"], stats["standard_deviation"], stats["mad"],
        group["outlier_count"], group["outlier_method"],
    ]


_STATS_HEADERS = [
    "گروه کالا", "منبع", "نوع عرضه", "ارز", "مبنای قیمت",
    "فروشندگان دارای شناسه منبع", "فروشندگان با نام غیرتأییدشده",
    "تعداد ردیف پیشنهاد", "نمونه قیمت مستقل", "تعداد نمونه آماری",
    "حداقل", "حداکثر", "میانگین", "میانه", "چارک اول Q1", "چارک سوم Q3",
    "IQR", "انحراف معیار نمونه", "MAD", "تعداد قیمت پرت", "روش تشخیص پرت",
]


def build_analysis(input_path: str | Path, profile_path: str | Path | None = None) -> tuple[dict[str, Any], str]:
    query, observations = load_observations(input_path)
    profile: dict[str, Any] = {}
    if profile_path:
        loaded = json.loads(Path(profile_path).read_text(encoding="utf-8"))
        profile = loaded.get("default", loaded) if isinstance(loaded, dict) else {}
    offer_rows, _ = collect_supplier_rows(observations, query, profile)
    result = analyze_supplier_rows(offer_rows, observations)
    result["query"] = query
    result["generated_from"] = Path(input_path).name
    result["methodology"] = {
        "seller_identity": "source + seller_id; name-only identities are flagged and not counted as verified IDs",
        "bulk_and_packaged": "separate statistical groups",
        "source_scope": "separate statistical groups; no cross-marketplace seller merge",
        "currency": "IRR and IRT remain separate; no implicit conversion",
        "display_units": {"mass": "per_kg", "volume": "per_liter", "length": "per_meter", "count": "per_count"},
        "deduplication": "latest observed row per source and seller within each comparable product group",
        "quantiles": "linear interpolation with position (n-1)*p",
        "outliers": "Tukey 1.5*IQR; applied only when at least four independent price samples exist",
        "outlier_reporting": "all valid samples and samples excluding flagged outliers are both reported",
        "price_basis": "asking prices only; source values and links are retained",
    }
    return result, query


def write_workbook(result: dict[str, Any], output_path: str | Path) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    except ImportError as exc:
        raise RuntimeError('Install optional dependency: pip install -e ".[reports]"') from exc

    wb = Workbook()
    summary = wb.active
    summary.title = "خلاصه بازار"
    bulk = wb.create_sheet("آمار فله")
    packaged = wb.create_sheet("آمار بسته‌بندی")
    outliers = wb.create_sheet("قیمت‌های پرت")
    sellers = wb.create_sheet("مقایسه فروشندگان")
    incomplete = wb.create_sheet("داده‌های ناقص")
    standardized = wb.create_sheet("داده‌های استانداردشده")

    navy, blue = "17365D", "1F4E78"
    thin = Side(style="hair", color="E7E6E6")

    def setup(ws, widths=None):
        ws.sheet_view.rightToLeft = True
        ws.sheet_view.showGridLines = False
        ws.freeze_panes = "A2"
        ws.sheet_view.zoomScale = 85
        for col, width in (widths or {}).items():
            ws.column_dimensions[col].width = width

    def add_table(ws, headers, rows, widths=None):
        setup(ws, widths)
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
            cell.fill = PatternFill("solid", fgColor=navy)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[1].height = 38
        for row in rows:
            ws.append(row)
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.font = Font(name="Arial", size=9)
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                cell.border = Border(bottom=thin)
        if ws.max_row >= 1 and ws.max_column:
            ws.auto_filter.ref = ws.dimensions

    summary_rows = [
        ["عبارت جست‌وجو", result.get("query") or "ثبت نشده"],
        ["فایل ورودی", result.get("generated_from", "")],
        ["تعداد ردیف‌های فروشنده", result["summary"]["input_seller_rows"]],
        ["گروه‌های آماری", result["summary"]["statistical_groups"]],
        ["نمونه‌های قیمت مستقل", result["summary"]["statistical_price_samples"]],
        ["قیمت‌های پرت", result["summary"]["outlier_samples"]],
        ["ردیف‌های نیازمند بررسی", result["summary"]["incomplete_rows"]],
        ["گروه‌های فله", result["summary"]["bulk_groups"]],
        ["گروه‌های بسته‌بندی", result["summary"]["packaged_groups"]],
        ["قاعده فروشنده", "هویت فروشنده با شناسه منبع؛ نام مشابه بین پلتفرم‌ها ادغام نمی‌شود."],
        ["قاعده فله/بسته‌بندی", "دو گروه آماری مستقل."],
        ["قاعده ارز", "ریال و تومان جداگانه؛ تبدیل خودکار انجام نمی‌شود."],
        ["قیمت پرت", "قیمت پرت حذف نمی‌شود؛ آمار با و بدون پرت ارائه می‌شود."],
        ["تفسیر", "قیمت اعلامی، قیمت معامله قطعی نیست و آمار بازار به‌تنهایی تضمین‌کننده کیفیت یا فروش نیست."],
    ]
    add_table(summary, ["شاخص", "مقدار / توضیح"], summary_rows, {"A": 34, "B": 105})

    bulk_rows = []
    packaged_rows = []
    for group in result["groups"]:
        target = bulk_rows if group["sale_format"] == "فله" else packaged_rows
        target.append(_stats_record(group, "with_outliers"))
        target.append(_stats_record(group, "without_outliers"))
    # Variant column makes the two calculations explicit.
    headers = _STATS_HEADERS + ["مبنای محاسبه"]
    bulk_rows = [row + ["با قیمت‌های پرت"] if i % 2 == 0 else row + ["بدون قیمت‌های پرت"] for i, row in enumerate(bulk_rows)]
    packaged_rows = [row + ["با قیمت‌های پرت"] if i % 2 == 0 else row + ["بدون قیمت‌های پرت"] for i, row in enumerate(packaged_rows)]
    widths = {chr(65+i): 20 for i in range(len(headers))}
    add_table(bulk, headers, bulk_rows, widths)
    add_table(packaged, headers, packaged_rows, widths)

    outlier_headers = ["محصول", "منبع", "فروشنده", "شناسه فروشنده", "نوع عرضه", "قیمت", "ارز", "واحد قیمت", "حد پایین", "حد بالا", "زمان مشاهده", "شناسه مشاهده", "لینک"]
    outlier_rows = [[x.get("product"), x.get("source"), x.get("seller"), x.get("seller_id"), x.get("sale_format"),
                     x.get("price"), x.get("currency"), x.get("price_unit"), x.get("lower_fence"), x.get("upper_fence"),
                     x.get("observed"), x.get("observation_id"), x.get("url")] for x in result["outliers"]]
    add_table(outliers, outlier_headers, outlier_rows, {"A": 28, "B": 14, "C": 24, "D": 20, "E": 16, "M": 55})

    seller_headers = ["محصول", "منبع", "فروشنده", "شناسه فروشنده", "مبنای هویت", "نوع عرضه", "قیمت استاندارد", "ارز", "واحد", "قیمت پرت؟", "زمان مشاهده", "شناسه مشاهده", "لینک"]
    seller_rows = [[x.get("product"), x.get("source"), x.get("seller"), x.get("seller_id"), x.get("seller_identity_basis"),
                    x.get("sale_format"), x.get("price"), x.get("currency"), x.get("price_unit"),
                    "بله" if x.get("is_outlier") else "خیر", x.get("observed"), x.get("observation_id"), x.get("url")]
                   for x in result["seller_comparison"]]
    add_table(sellers, seller_headers, seller_rows, {"A": 28, "B": 14, "C": 24, "D": 20, "M": 55})

    incomplete_headers = ["محصول", "منبع", "فروشنده", "شناسه فروشنده", "نوع عرضه", "شناسه مشاهده", "لینک", "علت نیاز به بررسی"]
    incomplete_rows = [[x.get("product"), x.get("source"), x.get("seller"), x.get("seller_id"), x.get("sale_format"),
                        x.get("observation_id"), x.get("url"), x.get("reasons")] for x in result["incomplete"]]
    add_table(incomplete, incomplete_headers, incomplete_rows, {"A": 28, "B": 14, "C": 24, "G": 55, "H": 55})

    standardized_headers = ["محصول", "منبع", "فروشنده", "شناسه فروشنده", "مبنای هویت", "نوع عرضه", "قیمت خام", "ارز", "نوع قیمت",
                            "مقدار استاندارد", "بعد", "واحد پایه", "قیمت به واحد پایه", "ارز نرمال‌شده",
                            "قیمت به واحد نمایشی", "واحد نمایشی", "گروه مقایسه", "وضعیت مقایسه", "علت منع", "شناسه مشاهده", "لینک"]
    standardized_rows = [[x.get("product"), x.get("source"), x.get("seller"), x.get("seller_id"), x.get("seller_identity_basis"),
                          x.get("seller_format"), x.get("amount"), x.get("currency"), x.get("price_kind"),
                          x.get("quantity_value"), x.get("quantity_dimension"), x.get("quantity_base_unit"),
                          x.get("normalized_price"), x.get("normalized_price_currency"), x.get("statistical_price"),
                          x.get("statistical_price_unit"), x.get("comparison_group"),
                          "قابل تحلیل" if x.get("comparison_group") and x.get("statistical_price") is not None else "غیرقابل تحلیل",
                          x.get("comparison_block_reasons"), x.get("observation_id"), x.get("url")]
                         for x in result["standardized"]]
    add_table(standardized, standardized_headers, standardized_rows, {"A": 28, "Q": 45, "S": 40, "U": 55})

    for ws in wb.worksheets:
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.page_setup.orientation = "landscape"
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build MEVERD multi-product market statistics from a saved JSON report.")
    parser.add_argument("--input", required=True, help="Saved report.json or observations JSON; no network requests are made.")
    parser.add_argument("--output", default="market-statistics.xlsx")
    parser.add_argument("--json-output", default=None)
    parser.add_argument("--profile", default=None)
    args = parser.parse_args(argv)
    result, _ = build_analysis(args.input, args.profile)
    write_workbook(result, args.output)
    json_path = Path(args.json_output) if args.json_output else Path(args.output).with_suffix(".json")
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": args.output, "json_output": str(json_path), **result["summary"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
