from datetime import datetime, timezone
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from run_product_trial import run_trial, validate_query
from meverd_market_intelligence.models import EvidenceType, MarketObservation, Quality, RecordType, Source

NOW = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)


def observation(oid, source, title):
    return MarketObservation(
        observation_id=oid, source=source, source_record_id=oid,
        source_url=f"https://example.test/{oid}", observed_at=NOW,
        record_type=RecordType.PRODUCT_LISTING, evidence_type=EvidenceType.LISTING_PRESENCE,
        product={"title": title}, seller=None, price=None, availability="unknown",
        quality=Quality("unrated", ()), collection={"adapter": "test_fixture"}, raw={"fixture": True},
    )


class FakeTorob:
    def __init__(self):
        self.search_calls, self.seller_calls = [], []
        self.last_search_meta = {"pages_fetched": 2, "raw_results": 6, "unique_observations": 6,
                                 "termination_reason": "short_page"}

    def search(self, query, *, max_pages):
        self.search_calls.append((query, max_pages))
        return [observation(f"t-{i}", Source.TOROB, query) for i in range(6)]

    def sellers(self, product_id, *, product_title, product_url):
        self.seller_calls.append(product_id)
        return []


class FakeNestApi:
    def __init__(self):
        self.calls = []
        self.last_search_meta = {"pages_fetched": 2, "raw_results": 6, "unique_observations": 6,
                                 "termination_reason": "empty_page"}

    def search(self, source, query, *, max_pages):
        self.calls.append((source, query, max_pages))
        return [observation(f"{source}-{i}", Source(source), query) for i in range(6)]


class ProductTrialTests(unittest.TestCase):
    def test_query_validation_trims_and_rejects_empty_or_long_values(self):
        self.assertEqual(validate_query("  محصول جدید  "), "محصول جدید")
        with self.assertRaises(ValueError):
            validate_query(" ")
        with self.assertRaises(ValueError):
            validate_query("x" * 121)

    def test_trial_collects_more_than_five_per_source_and_persists_report(self):
        with tempfile.TemporaryDirectory() as directory:
            torob, nestapi = FakeTorob(), FakeNestApi()
            result = run_trial("محصول آزمایشی", output_dir=directory, torob_client=torob,
                               nestapi_client=nestapi, as_of=NOW)
            self.assertEqual(result["exit_status"], "completed")
            self.assertEqual(result["observation_count"], 18)
            self.assertEqual(result["source_counts"], {"basalam": 6, "digikala": 6, "torob": 6})
            self.assertEqual(torob.search_calls, [("محصول آزمایشی", 1000)])
            self.assertEqual(torob.seller_calls, [f"t-{i}" for i in range(6)])
            self.assertEqual(len(nestapi.calls), 2)
            self.assertIsNone(result["collection_policy"]["fixed_result_cap_per_source"])
            self.assertIsNone(result["collection_policy"]["torob_seller_offer_cap"])
            for name in ("observations.sqlite3", "observations.json", "report.json", "summary.md"):
                self.assertTrue((Path(directory) / name).exists())

    def test_torob_490_stops_remaining_seller_probes(self):
        class GatedTorob(FakeTorob):
            def sellers(self, product_id, *, product_title, product_url):
                self.seller_calls.append(product_id)
                from meverd_market_intelligence.collectors.torob import TorobRequestError
                raise TorobRequestError("HTTP 490", status_code=490)
        with tempfile.TemporaryDirectory() as directory:
            torob, nestapi = GatedTorob(), FakeNestApi()
            result = run_trial("محصول آزمایشی", output_dir=directory, torob_client=torob,
                               nestapi_client=nestapi, as_of=NOW)
            self.assertEqual(len(torob.seller_calls),1)
            self.assertEqual(result["source_status"]["torob"]["seller_products_skipped_after_stop"],5)
            self.assertTrue(result["source_status"]["torob"]["seller_status"].startswith("stopped:provider_http_490"))
            self.assertEqual(result["exit_status"],"partial")

    def test_repeat_trial_is_idempotent_for_same_observation_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            for _ in range(2):
                run_trial("محصول آزمایشی", output_dir=directory, torob_client=FakeTorob(),
                          nestapi_client=FakeNestApi(), as_of=NOW)
            import json
            report = json.loads((Path(directory) / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["persistence"]["inserted"], 0)
            self.assertEqual(report["persistence"]["duplicates"], 18)
            self.assertEqual(report["observation_count"], 18)

    def test_source_failure_is_partial_without_losing_other_sources(self):
        class BrokenTorob:
            last_search_meta = {}
            def search(self, query, *, max_pages):
                raise RuntimeError("offline")
        with tempfile.TemporaryDirectory() as directory:
            result = run_trial("محصول آزمایشی", output_dir=directory, torob_client=BrokenTorob(),
                               nestapi_client=FakeNestApi(), as_of=NOW)
            self.assertEqual(result["exit_status"], "partial")
            self.assertEqual(result["source_status"]["torob"]["status"], "failed")
            self.assertEqual(result["observation_count"], 12)


if __name__ == "__main__":
    unittest.main()
