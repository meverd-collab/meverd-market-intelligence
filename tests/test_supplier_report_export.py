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
        self.assertEqual(offers[0]["relevance_status"],"مرتبط مستقیم")
        self.assertEqual(offers[1]["relevance_status"],"ماده اولیه احتمالی")

    def test_lavashak_relevance_separates_adjacent_products_and_unrelated_sweets(self):
        titles = [
            ("لواشک آلو 250 گرم", "مرتبط مستقیم"),
            ("ترشک آلوچه 400 گرم", "محصول مجاور"),
            ("آلو خشک ترشینو 700 گرم", "ماده اولیه احتمالی"),
            ("تافی ترش ترشی سون 1000 گرم", "نامرتبط"),
            ("ترشک لواشکی ترشی سون 230 گرم", "محصول لواشکی/ترکیبی"),
        ]
        for idx, (title, expected) in enumerate(titles):
            item = self.observation(sid=f"relevance-{idx}")
            item["product"]["title"] = title
            offers, _ = MODULE.collect_supplier_rows([item], query="لواشک")
            self.assertEqual(offers[0]["relevance_status"], expected, title)

    def test_persian_spacing_and_diacritics_do_not_misclassify_zard_alu_as_plum(self):
        score, status = MODULE._relevance("لواشک", "برگه زرد آلو آفتابی 250 گرم")
        self.assertEqual(status, "ماده اولیه احتمالی")
        self.assertEqual(score, 0.35)

    def test_evidence_score_is_separate_from_commercial_rank(self):
        row=self.observation()
        row["product"]["title"]="محصول"
        row["product"]["sale_unit"]="kg"
        row["price"].update({"amount":100,"currency":"IRT"})
        offers,ranks=MODULE.collect_supplier_rows([row],query="محصول")
        self.assertGreater(offers[0]["evidence_quality_score"],0)
        self.assertEqual(offers[0]["evidence_coverage"],"شواهد نسبتاً کامل")
        # Generic queries retain the legacy generic relevance label; lavashak queries use the detailed taxonomy.
        self.assertEqual(offers[0]["relevance_status"],"مرتبط مستقیم")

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
            self.assertEqual(offers["AE1"].value,"مقدار فروش نرمال‌شده")
            self.assertEqual(offers["AO1"].value,"مجاز برای مقایسه قیمت؟")
            self.assertEqual(offers["AQ1"].value,"دامنه قیمت نرمال‌شده")
            self.assertIn("COUNTIFS",ranking["S2"].value)
            self.assertIn("تأییدشده",ranking["M2"].value)

    def test_comparison_requires_two_distinct_sellers_and_same_product_identity(self):
        a=self.observation(sid="seller-a")
        b=self.observation(sid="seller-b")
        a["product"]["title"]="لواشک آلو 250 گرم"
        b["product"]["title"]="لواشک آلو 500 گرم"
        a["price"].update({"amount":100000,"currency":"IRT","price_kind":"asking"})
        b["price"].update({"amount":180000,"currency":"IRT","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([a,b],query="لواشک")
        self.assertEqual([x["normalized_price"] for x in offers],[400.0,360.0])
        self.assertTrue(all(x["comparison_eligible"] for x in offers))
        self.assertEqual([x["comparison_peer_count"] for x in offers],[2,2])
        self.assertEqual(len({x["comparison_group"] for x in offers}),1)

    def test_different_flavours_or_grades_are_not_compared(self):
        a=self.observation(sid="seller-a")
        b=self.observation(sid="seller-b")
        a["product"]["title"]="لواشک آلو 250 گرم"
        b["product"]["title"]="لواشک انار 250 گرم"
        for item in (a,b):
            item["price"].update({"amount":100000,"currency":"IRT","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([a,b],query="لواشک")
        self.assertTrue(all(x["normalized_price"] is not None for x in offers))
        self.assertTrue(all(not x["comparison_eligible"] for x in offers))
        self.assertTrue(all(x["comparison_peer_count"] == 1 for x in offers))

    def test_model_numbers_remain_part_of_product_identity(self):
        a=self.observation(sid="model-1200")
        b=self.observation(sid="model-1400")
        a["product"]["title"]="چسب صنعتی مدل 10 طول 10 متر"
        b["product"]["title"]="چسب صنعتی مدل 20 طول 10 متر"
        for item in (a,b):
            item["price"].update({"amount":100000,"currency":"IRT","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([a,b])
        self.assertNotEqual(offers[0]["comparison_group"],offers[1]["comparison_group"])
        self.assertTrue(all(not x["comparison_eligible"] for x in offers))

    def test_bulk_and_packaged_offers_are_never_in_same_comparison_group(self):
        bulk=self.observation(sid="bulk")
        pack=self.observation(sid="pack")
        bulk["product"].update({"title":"نخودچی فله هر کیلو","sale_unit":"kg"})
        pack["product"]["title"]="نخودچی بسته 1000 گرم"
        for item in (bulk,pack):
            item["price"].update({"amount":250000,"currency":"IRT","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([bulk,pack],query="نخودچی")
        self.assertNotEqual(offers[0]["comparison_group"],offers[1]["comparison_group"])
        self.assertTrue(all(not x["comparison_eligible"] for x in offers))

    def test_multipack_count_and_mixed_quantity_are_blocked(self):
        items=[]
        for sid,title in (("multi","چسب بسته 2 عددی 10 متر"),("mixed","لواشک 250 گرم به همراه آلو 100 گرم")):
            item=self.observation(sid=sid)
            item["product"]["title"]=title
            item["price"].update({"amount":100000,"currency":"IRT","price_kind":"asking"})
            items.append(item)
        offers,_=MODULE.collect_supplier_rows(items)
        self.assertTrue(all(x["normalized_price"] is None for x in offers))
        self.assertIn("multipack_count_ambiguous",offers[0]["comparison_block_reasons"])
        self.assertIn("multiple_or_mixed_quantities",offers[1]["comparison_block_reasons"])

    def test_volume_length_and_count_use_consistent_base_units(self):
        cases=[("شامپو 1 لیتر","volume","ml",1000.0),
               ("چسب 2 متر","length","mm",2000.0),
               ("مداد 10 عدد","count","count",10.0)]
        for idx,(title,dimension,unit,quantity) in enumerate(cases):
            item=self.observation(sid=f"seller-{idx}")
            item["product"]["title"]=title
            item["price"].update({"amount":100000,"currency":"IRT","price_kind":"asking"})
            offers,_=MODULE.collect_supplier_rows([item])
            self.assertEqual(offers[0]["quantity_dimension"],dimension)
            self.assertEqual(offers[0]["quantity_base_unit"],unit)
            self.assertEqual(offers[0]["quantity_value"],quantity)

    def test_product_profile_can_disable_a_quantity_dimension(self):
        item=self.observation()
        item["product"]["title"]="چسب 2 متر"
        item["price"].update({"amount":100000,"currency":"IRT","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([item],profile={"allowed_dimensions":["mass"],"accepted_currencies":["IRT"]})
        self.assertIsNone(offers[0]["normalized_price"])
        self.assertIn("dimension_not_allowed_by_product_profile",offers[0]["comparison_block_reasons"])

    def test_unreliable_seller_price_cannot_be_comparison_eligible(self):
        a=self.observation(sid="seller-a")
        b=self.observation(sid="seller-b")
        for item in (a,b):
            item["product"]["title"]="لواشک آلو 250 گرم"
            item["price"].update({"amount":100000,"currency":"IRT","price_kind":"asking"})
        a["seller"]["price_unreliable"]=True
        offers,_=MODULE.collect_supplier_rows([a,b])
        self.assertFalse(offers[0]["comparison_eligible"])
        self.assertIn("seller_price_marked_unreliable",offers[0]["comparison_block_reasons"])
        self.assertFalse(offers[1]["comparison_eligible"])
        self.assertEqual(offers[1]["comparison_peer_count"],1)

    def test_currency_and_price_basis_are_mandatory(self):
        item=self.observation()
        item["product"]["title"]="لواشک آلو 250 گرم"
        item["price"].update({"amount":100000,"currency":"unknown","price_kind":"asking"})
        offers,_=MODULE.collect_supplier_rows([item])
        self.assertIsNone(offers[0]["normalized_price"])
        self.assertIn("currency_unknown",offers[0]["comparison_block_reasons"])

    def test_missing_observations_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json"; p.write_text('{"query":"x"}',encoding="utf-8")
            with self.assertRaises(ValueError): MODULE.load_observations(p)
if __name__=="__main__": unittest.main()
