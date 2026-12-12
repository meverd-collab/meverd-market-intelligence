import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import probe_live_sources


class FakeTorob:
    def __init__(self, timeout):
        self.calls = 0

    def sellers(self, product_id):
        self.calls += 1
        return [object()]


class FakeNestApi:
    def __init__(self, timeout):
        self.calls = 0
        self.last_search_meta_by_source = {"basalam": {"pages_fetched": 1}}

    def search(self, source, query, *, max_pages):
        self.calls += 1
        assert source == "basalam"
        assert max_pages == 1
        return [object()]


class LiveProbeScriptTests(unittest.TestCase):
    @patch.object(probe_live_sources, "NestApiClient", FakeNestApi)
    @patch.object(probe_live_sources, "TorobClient", FakeTorob)
    def test_exactly_one_read_only_request_per_source(self):
        report = probe_live_sources.run_probes("لواشک", "product-id")
        self.assertEqual(report["request_budget"], {
            "torob_seller_details": 1, "basalam_search_page_1": 1
        })
        self.assertEqual(report["request_attempts"], {
            "torob_seller_details": 1, "basalam_search_page_1": 1
        })
        self.assertEqual(report["sources"]["torob"]["seller_offers_returned"], 1)
        self.assertEqual(report["sources"]["basalam"]["observations_returned"], 1)

    @patch.object(probe_live_sources, "NestApiClient", FakeNestApi)
    @patch.object(probe_live_sources, "TorobClient", FakeTorob)
    def test_provider_errors_are_recorded_without_crashing(self):
        class BrokenTorob(FakeTorob):
            def sellers(self, product_id):
                raise RuntimeError("test provider failure")
        with patch.object(probe_live_sources, "TorobClient", BrokenTorob):
            report = probe_live_sources.run_probes("لواشک", "product-id")
        self.assertEqual(report["sources"]["torob"]["status"], "error")
        self.assertIn("test provider failure", report["sources"]["torob"]["diagnostic"])


if __name__ == "__main__":
    unittest.main()
