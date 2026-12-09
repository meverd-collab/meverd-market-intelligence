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
        record_type=RecordType.PRODUCT_LISTING,
        evidence_type=EvidenceType.LISTING_PRESENCE,
        product={"title": title}, seller=None, price=None,
        availability="unknown", quality=Quality("unrated", ()),
        collection={"adapter": "test_fixture"}, raw={"fixture": True},
    )


class FakeTorob:
    def __init__(self):
        self.search_calls, self.seller_calls = [], []

    def search(self, query, *, limit, page):
        self.search_calls.append((query, limit, page))
        return [observation("t-1", Source.TOROB, query)] if page == 0 else []

    def sellers(self, product_id, *, product_title, product_url):
        self.seller_calls.append(product_id)
        return []


class FakeNestApi:
    def __init__(self):
        self.calls = []

    def search(self, source, query, *, limit, page):
        self.calls.append((source, query, limit, page))
        return [observation(f"{source}-1", Source(source), query)] if page == 1 else []


class ProductTrialTests(unittest.TestCase):
    """Offline orchestration tests; fake clients ensure no marketplace network calls."""
    def test_query_validation_trims_and_rejects_empty_or_long_values(self):
        self.assertEqual(validate_query("  محصول جدید  "), "محصول جدید")
        with self.assertRaises(ValueError):
            validate_query(" ")
        with self.assertRaises(ValueError):
            validate_query("x" * 121)

    def test_one_trial_collects_three_sources_and_persists_report(self):
        with tempfile.TemporaryDirectory() as directory:
            torob, nestapi = FakeTorob(), FakeNestApi()
            result = run_trial(
                "محصول آزمایشی", output_dir=directory, torob_client=torob,
                nestapi_client=nestapi, as_of=NOW,
            )
            self.assertEqual(result["exit_status"], "completed")
            self.assertEqual(result["observation_count"], 3)
            self.assertEqual(result["source_counts"], {"basalam": 1, "digikala": 1, "torob": 1})
            self.assertEqual(torob.search_calls, [("محصول آزمایشی", 50, 0)])
            self.assertEqual(torob.seller_calls, ["t-1"])
            self.assertEqual(len(nestapi.calls), 3)
            for name in ("observations.sqlite3", "observations.json", "report.json", "summary.md"):
                self.assertTrue((Path(directory) / name).exists())

    def test_repeat_trial_is_idempotent_for_same_observation_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            for _ in range(2):
                run_trial(
                    "محصول آزمایشی", output_dir=directory, torob_client=FakeTorob(),
                    nestapi_client=FakeNestApi(), as_of=NOW,
                )
            import json
            report = json.loads((Path(directory) / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["persistence"]["inserted"], 0)
            self.assertEqual(report["persistence"]["duplicates"], 3)
            self.assertEqual(report["observation_count"], 3)

    def test_source_failure_is_partial_without_losing_other_sources(self):
        class BrokenTorob:
            def search(self, query, *, limit, page):
                raise RuntimeError("offline")

        with tempfile.TemporaryDirectory() as directory:
            result = run_trial(
                "محصول آزمایشی", output_dir=directory, torob_client=BrokenTorob(),
                nestapi_client=FakeNestApi(), as_of=NOW,
            )
            self.assertEqual(result["exit_status"], "partial")
            self.assertEqual(result["source_status"]["torob"]["status"], "failed")
            self.assertEqual(result["observation_count"], 2)


if __name__ == "__main__":
    unittest.main()
