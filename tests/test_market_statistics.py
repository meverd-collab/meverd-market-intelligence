"""Offline tests for the multi-product market statistics engine."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from meverd_market_intelligence.market_statistics import analyze_supplier_rows

SPEC = importlib.util.spec_from_file_location("analyze_market_report", ROOT / "scripts" / "analyze_market_report.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class MarketStatisticsTests(unittest.TestCase):
    def row(self, seller, price, *, source="torob", sale_format="بسته‌بندی", group="sku|mass|g|بسته‌بندی|IRT|asking|torob", observed="2026-12-01T10:00:00+00:00"):
        return {
            "product": "لواشک آلو 1 کیلو بسته‌بندی",
            "source": source,
            "seller": seller,
            "seller_id": seller,
            "seller_identity_basis": "source_seller_id",
            "seller_format": sale_format,
            "comparison_group": group,
            "comparison_identity": "لواشک آلو",
            "normalized_price": price / 1000,
            "normalized_price_currency": "IRT",
            "price_kind": "asking",
            "quantity_dimension": "mass",
            "quantity_confidence": "high",
            "seller_price_unreliable": False,
            "comparison_block_reasons": "",
            "observation_id": f"{source}-{seller}-{observed}",
            "record_id": f"{source}-{seller}",
            "observed": observed,
            "url": "https://example.test/offer",
            "amount": price,
            "currency": "IRT",
        }

    def test_outliers_reported_with_and_without_outliers(self):
        rows = [self.row(f"s{i}", value) for i, value in enumerate([100000, 101000, 99000, 1000000])]
        result = analyze_supplier_rows(rows)
        group = result["groups"][0]
        self.assertEqual(group["outlier_count"], 1)
        self.assertEqual(group["with_outliers"]["sample_count"], 4)
        self.assertEqual(group["without_outliers"]["sample_count"], 3)
        self.assertEqual(len(result["outliers"]), 1)

    def test_small_samples_do_not_claim_outlier_detection(self):
        result = analyze_supplier_rows([self.row("s1", 100000), self.row("s2", 101000), self.row("s3", 99000)])
        group = result["groups"][0]
        self.assertEqual(group["outlier_count"], 0)
        self.assertEqual(group["outlier_method"], "not_applied_sample_below_4")
        self.assertEqual(group["with_outliers"], group["without_outliers"])

    def test_same_seller_is_deduplicated_to_latest_observation(self):
        older = self.row("s1", 100000, observed="2026-12-01T10:00:00+00:00")
        newer = self.row("s1", 120000, observed="2026-12-02T10:00:00+00:00")
        result = analyze_supplier_rows([older, newer, self.row("s2", 110000)])
        self.assertEqual(result["groups"][0]["deduplicated_price_samples"], 2)
        s1 = [x for x in result["seller_comparison"] if x["seller_id"] == "s1"][0]
        self.assertEqual(s1["price"], 120000)

    def test_source_and_sale_format_are_kept_separate(self):
        base = self.row("s1", 100000)
        other_source = self.row("s1", 100000, source="digikala", group="sku|mass|g|بسته‌بندی|IRT|asking|digikala")
        bulk = self.row("s2", 100000, sale_format="فله", group="sku|mass|g|فله|IRT|asking|torob")
        result = analyze_supplier_rows([base, other_source, bulk])
        self.assertEqual(len(result["groups"]), 3)
        self.assertEqual({x["source"] for x in result["groups"]}, {"torob", "digikala"})
        self.assertEqual({x["sale_format"] for x in result["groups"]}, {"فله", "بسته‌بندی"})

    def test_unknown_seller_identity_is_not_counted_as_verified(self):
        row = self.row("نام فروشگاه", 100000)
        row["seller_identity_basis"] = "name_only_unverified"
        result = analyze_supplier_rows([row])
        group = result["groups"][0]
        self.assertEqual(group["verified_seller_count"], 0)
        self.assertEqual(group["name_only_seller_count"], 1)
        self.assertIn("seller_identity_name_only_unverified", result["incomplete"][0]["reasons"])

    def test_currency_or_invalid_price_blocks_statistics(self):
        row = self.row("s1", 100000)
        row["normalized_price_currency"] = "unknown"
        result = analyze_supplier_rows([row])
        self.assertEqual(result["groups"], [])
        self.assertEqual(len(result["incomplete"]), 1)

    def test_report_input_supports_multiple_products_and_missing_seller_records(self):
        observations = []
        for index, price in enumerate([100000, 101000, 99000, 1000000]):
            observations.append({
                "observation_id": f"obs-{index}", "source": "torob",
                "source_record_id": f"product-{index}", "source_url": "https://example.test/offer",
                "observed_at": f"2026-12-0{index+1}T10:00:00+00:00",
                "product": {"title": "لواشک آلو 1 کیلو بسته‌بندی"},
                "seller": {"id": f"seller-{index}", "name": f"فروشگاه {index}", "price_unreliable": False},
                "price": {"amount": price, "currency": "IRT", "price_kind": "asking"},
                "availability": "available", "quality": {"issues": []}, "raw": {},
            })
        observations.append({
            "observation_id": "missing-seller", "source": "basalam",
            "source_url": "https://example.test/missing", "product": {"title": "محصول بدون فروشنده"},
            "seller": None, "price": {"amount": 1000, "currency": "IRT", "price_kind": "asking"},
        })
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "report.json"
            input_path.write_text(json.dumps({"query": "لواشک", "observations": observations}, ensure_ascii=False), encoding="utf-8")
            result, query = MODULE.build_analysis(input_path)
        self.assertEqual(query, "لواشک")
        self.assertEqual(result["summary"]["statistical_groups"], 1)
        self.assertEqual(result["summary"]["outlier_samples"], 1)
        self.assertTrue(any("seller_record_or_identity_missing" in x["reasons"] for x in result["incomplete"]))
        self.assertTrue(any(x.get("seller_identity_basis") == "missing" for x in result["standardized"]))

    def test_excel_workbook_contains_all_seven_sheets(self):
        observations = []
        for index, price in enumerate([100000, 110000]):
            observations.append({
                "observation_id": f"excel-{index}", "source": "torob",
                "source_record_id": f"excel-product-{index}", "source_url": "https://example.test/offer",
                "observed_at": f"2026-12-0{index+1}T10:00:00+00:00",
                "product": {"title": "لواشک آلو 1 کیلو بسته‌بندی"},
                "seller": {"id": f"excel-seller-{index}", "name": f"فروشگاه {index}", "price_unreliable": False},
                "price": {"amount": price, "currency": "IRT", "price_kind": "asking"},
                "availability": "available", "quality": {"issues": []}, "raw": {},
            })
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "report.json"
            output_path = Path(directory) / "market-statistics.xlsx"
            input_path.write_text(json.dumps({"query": "لواشک", "observations": observations}, ensure_ascii=False), encoding="utf-8")
            result, _ = MODULE.build_analysis(input_path)
            MODULE.write_workbook(result, output_path)
            from openpyxl import load_workbook
            workbook = load_workbook(output_path, read_only=True, data_only=True)
            self.assertEqual(workbook.sheetnames, [
                "خلاصه بازار", "آمار فله", "آمار بسته‌بندی", "قیمت‌های پرت",
                "مقایسه فروشندگان", "داده‌های ناقص", "داده‌های استانداردشده",
            ])
            self.assertEqual(workbook["آمار بسته‌بندی"].max_row, 3)
            workbook.close()


if __name__ == "__main__":
    unittest.main()
