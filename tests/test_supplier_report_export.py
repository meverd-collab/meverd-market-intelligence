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
    def test_explicit_bulk_and_packaged_formats(self):
        bulk=self.observation()
        bulk["product"]["title"]="نخودچی فله یک کیلویی"
        packaged=self.observation(sid="s2")
        packaged["product"]["title"]="نخودچی بسته‌بندی ۵۰۰ گرمی"
        unclear=self.observation(sid="s3")
        unclear["product"]["title"]="نخودچی یک کیلویی"
        rows,_=MODULE.collect_supplier_rows([bulk,packaged,unclear])
        self.assertEqual([x["product_format"] for x in rows],["فله","بسته‌بندی‌شده","نامشخص"])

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
    def test_missing_observations_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json"; p.write_text('{"query":"x"}',encoding="utf-8")
            with self.assertRaises(ValueError): MODULE.load_observations(p)
if __name__=="__main__": unittest.main()
