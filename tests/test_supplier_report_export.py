"""Offline tests for supplier-report data preparation."""
import importlib.util, json, tempfile, unittest
from pathlib import Path
SCRIPT=Path(__file__).resolve().parents[1]/"scripts"/"export_supplier_report.py"
SPEC=importlib.util.spec_from_file_location("supplier_report_export",SCRIPT)
MODULE=importlib.util.module_from_spec(SPEC); assert SPEC and SPEC.loader; SPEC.loader.exec_module(MODULE)

class SupplierReportTests(unittest.TestCase):
    def observation(self, source="torob", sid="s1", at="2026-12-08T10:00:00+00:00"):
        return {"observation_id":f"{source}-{sid}-{at}","source":source,"source_record_id":"listing","record_type":"product_listing",
          "source_url":"https://example.test/offer","observed_at":at,"product":{"title":"Product","seller_offer_count_reported":1},
          "seller":{"id":sid,"name":"Vendor","city":"Tehran","price_unreliable":False},"price":{"amount":100,"currency":"unknown","price_kind":"asking"},
          "availability":"unknown","quality":{"issues":["currency_unknown"]},"raw":{}}
    def test_only_seller_records_included(self):
        offers,ranks=MODULE.collect_supplier_rows([self.observation(),{"seller":None}])
        self.assertEqual((len(offers),len(ranks)),(1,1))
        self.assertEqual(offers[0]["seller_city"],"Tehran")
        self.assertEqual(offers[0]["seller_price_unreliable"],False)
        self.assertEqual(offers[0]["record_type"],"product_listing")
        self.assertEqual(offers[0]["reported_offer_count"],1)
    def test_seller_identity_is_source_scoped(self):
        offers,ranks=MODULE.collect_supplier_rows([self.observation("torob","same"),self.observation("basalam","same")])
        self.assertEqual((len(offers),len(ranks)),(2,2))
    def test_latest_row_for_ranking_and_all_rows_for_history(self):
        offers,ranks=MODULE.collect_supplier_rows([self.observation(at="2026-12-07T10:00:00+00:00"),self.observation()])
        self.assertEqual(len(offers),2); self.assertEqual(len(ranks),1)
        self.assertTrue(ranks[0]["observed"].startswith("2026-12-08"))
    def test_array_and_report_input(self):
        sample=[self.observation()]
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"obs.json",Path(d)/"report.json"
            a.write_text(json.dumps(sample),encoding="utf-8")
            b.write_text(json.dumps({"query":"Product","observations":sample}),encoding="utf-8")
            self.assertEqual(len(MODULE.load_observations(a)[1]),1)
            self.assertEqual(MODULE.load_observations(b)[0],"Product")

    def test_bulk_and_packaged_formats_and_per_kg_price(self):
        bulk=self.observation()
        bulk["product"].update({"title":"نخودچی فله هر کیلو","sale_unit":"kg"})
        bulk["price"].update({"amount":250000,"currency":"IRT","price_kind":"asking"})
        packaged=self.observation(sid="s2")
        packaged["product"].update({"title":"نخودچی بسته 500 گرمی","sale_unit":"g","package_quantity":"500"})
        packaged["price"].update({"amount":150000,"currency":"IRT","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([bulk,packaged])
        self.assertEqual(offers[0]["seller_format"],"فله")
        self.assertEqual(offers[0]["price_per_kg"],250000)
        self.assertEqual(offers[1]["seller_format"],"بسته‌بندی")
        self.assertEqual(offers[1]["price_per_kg"],300000)

    def test_unknown_currency_or_mass_never_gets_per_kg_price(self):
        item=self.observation()
        item["product"]["title"]="نخودچی فله هر کیلو"
        item["product"]["sale_unit"]="kg"
        item["price"]["currency"]="unknown"
        offers,_=MODULE.collect_supplier_rows([item])
        self.assertIsNone(offers[0]["price_per_kg"])

    def test_explicit_single_mass_bulk_and_packaged_prices(self):
        bulk=self.observation(sid="bulk")
        bulk["product"]["title"]="نخودچی دو آتیشه فله 2000 گرمی"
        bulk["price"].update({"amount":1890000,"currency":"IRT","price_kind":"asking"})
        packaged=self.observation(sid="pack")
        packaged["product"]["title"]="نخودچی خام ممتاز سرمد - 400 گرم"
        packaged["price"].update({"amount":280000,"currency":"IRT","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([bulk,packaged])
        self.assertEqual(offers[0]["seller_format"],"فله")
        self.assertEqual(offers[0]["price_per_kg"],945000)
        self.assertEqual(offers[1]["seller_format"],"بسته‌بندی")
        self.assertEqual(offers[1]["price_per_kg"],700000)

    def test_multi_weight_and_multipack_titles_are_not_normalized(self):
        ambiguous=self.observation(sid="combo")
        ambiguous["product"]["title"]="نخودچی 350 گرم به همراه کشمش 500 گرم بسته 2 عددی"
        ambiguous["price"].update({"amount":700000,"currency":"IRT","price_kind":"asking"})
        multipack=self.observation(sid="multipack")
        multipack["product"]["title"]="نخودچی 500 گرمی بسته 2 عددی"
        multipack["price"].update({"amount":300000,"currency":"IRT","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([ambiguous,multipack])
        self.assertTrue(all(x["price_per_kg"] is None for x in offers))

    def test_bulk_unit_without_mass_requires_explicit_kg_basis(self):
        item=self.observation(sid="bulk-unit")
        item["product"].update({"title":"نخودچی فله هر کیلو","sale_unit":"kg"})
        item["price"].update({"amount":250000,"currency":"IRT","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([item])
        self.assertEqual(offers[0]["price_per_kg"],250000)

    def test_ambiguous_currency_never_normalizes_even_with_mass(self):
        item=self.observation(sid="currency")
        item["product"]["title"]="نخودچی فله 1000 گرم"
        item["price"].update({"amount":250000,"currency":"unknown","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([item])
        self.assertIsNone(offers[0]["price_per_kg"])

    def test_query_relevance_labels_but_does_not_drop_off_topic_offers(self):
        rows=[self.observation(sid="match"),self.observation(sid="other")]
        rows[0]["product"]["title"]="لواشک آلو"
        rows[1]["product"]["title"]="قیصی خشک"
        offers,ranks=MODULE.collect_supplier_rows(rows,query="لواشک")
        self.assertEqual(len(offers),2)
        self.assertEqual(len(ranks),2)
        self.assertEqual(offers[0]["relevance_status"],"مرتبط")
        self.assertEqual(offers[1]["relevance_status"],"احتمالاً نامرتبط")

    def test_evidence_score_is_separate_from_commercial_rank(self):
        row=self.observation()
        row["product"]["title"]="محصول"
        row["product"]["sale_unit"]="kg"
        row["price"].update({"amount":100,"currency":"IRT"})
        offers,ranks=MODULE.collect_supplier_rows([row],query="محصول")
        self.assertGreater(offers[0]["evidence_quality_score"],0)
        self.assertEqual(offers[0]["evidence_coverage"],"شواهد نسبتاً کامل")
        self.assertEqual(offers[0]["relevance_status"],"مرتبط")

    def test_workbook_contains_evidence_and_relevance_columns(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl optional dependency is not installed")
        item=self.observation()
        item["product"]["title"]="لواشک آلو"
        item["price"].update({"amount":100,"currency":"IRT"})
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"report.json"
            output=Path(d)/"report.xlsx"
            source.write_text(json.dumps({"query":"لواشک","observations":[item]},ensure_ascii=False),encoding="utf-8")
            result=MODULE.build_workbook(source,output)
            wb=openpyxl.load_workbook(output,data_only=False)
            ranking=wb["رتبه‌بندی فروشندگان"]
            offers=wb["پیشنهادهای فروش"]
            self.assertEqual(result["evidence_scored_rows"],1)
            self.assertEqual(result["relevance_labeled_rows"],1)
            self.assertEqual(ranking["R1"].value,"امتیاز کیفیت شواهد /۱۰۰")
            self.assertEqual(ranking["S1"].value,"اولویت بررسی شواهد")
            self.assertEqual(offers["AC1"].value,"امتیاز ارتباط")
            self.assertEqual(offers["AD1"].value,"وضعیت ارتباط")
            self.assertIn("COUNTIFS",ranking["S2"].value)
            self.assertIn("تأییدشده",ranking["M2"].value)

    def test_missing_observations_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json"; p.write_text('{"query":"x"}',encoding="utf-8")
            with self.assertRaises(ValueError): MODULE.load_observations(p)
if __name__=="__main__": unittest.main()
