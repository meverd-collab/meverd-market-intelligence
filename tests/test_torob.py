from datetime import datetime, timezone
import json
from urllib.error import HTTPError
import unittest
from unittest.mock import patch

from meverd_market_intelligence.collectors.torob import (
    SEARCH_URL, TorobClient, TorobRequestError, parse_torob, parse_torob_sellers,
)
from meverd_market_intelligence.models import EvidenceType, RecordType, Source

OBSERVED_AT = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)


class Response:
    def __init__(self, payload):
        self.payload = payload
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size):
        return json.dumps(self.payload).encode("utf-8")


class TorobAdapterTests(unittest.TestCase):
    def test_maps_search_card_without_assuming_price_currency(self):
        payload = {"results": [{
            "random_key": "torob-product-key", "name1": "چسب پهن ۵ سانتی",
            "price": 357500,
            "web_client_absolute_url": "https://torob.com/p/12345678-1234-1234-1234-123456789abc/",
            "image": "https://images.example/tape.jpg",
        }]}
        row = parse_torob(payload, observed_at=OBSERVED_AT)[0]
        self.assertEqual(row.source, Source.TOROB)
        self.assertEqual(row.record_type, RecordType.SEARCH_RESULT)
        self.assertEqual(row.evidence_type, EvidenceType.LISTING_PRESENCE)
        self.assertEqual(row.source_record_id, "torob-product-key")
        self.assertEqual(row.product["title"], "چسب پهن ۵ سانتی")
        self.assertEqual(row.product["source_price_raw"], 357500)
        self.assertIsNone(row.price)
        self.assertIn("torob_search_price_currency_and_unit_unverified", row.quality.issues)

    def test_parser_keeps_more_than_five_results_by_default(self):
        rows = parse_torob({"results": [{"random_key": str(i), "name1": f"کالا {i}"} for i in range(12)]},
                           observed_at=OBSERVED_AT)
        self.assertEqual(len(rows), 12)

    def test_explicit_limit_remains_optional_for_callers(self):
        payload = {"results": [{"random_key": str(i), "name1": f"کالا {i}"} for i in range(10)]}
        self.assertEqual(len(parse_torob(payload, observed_at=OBSERVED_AT, limit=5)), 5)

    def test_seller_parser_keeps_more_than_fifty_offers_by_default(self):
        payload = {"count": 70, "results": [
            {"shop_id": i, "shop_name": f"فروشنده {i}", "price": 1000 + i}
            for i in range(70)
        ]}
        rows = parse_torob_sellers(payload, product_id="product-1", observed_at=OBSERVED_AT)
        self.assertEqual(len(rows), 70)
        self.assertEqual(rows[-1].seller["id"], 69)

    def test_same_product_id_with_different_payloads_gets_distinct_observation_ids(self):
        rows = parse_torob({"results": [
            {"random_key": "same-product", "name1": "عنوان اول"},
            {"random_key": "same-product", "name1": "عنوان دوم"},
        ]}, observed_at=OBSERVED_AT)
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0].observation_id, rows[1].observation_id)

    def test_extracts_product_key_from_url_when_needed(self):
        rows = parse_torob([{"title": "محصول آزمایشی",
            "url": "https://torob.com/p/12345678-1234-1234-1234-123456789abc/"}],
            observed_at=OBSERVED_AT)
        self.assertEqual(rows[0].source_record_id, "12345678-1234-1234-1234-123456789abc")

    def test_builds_canonical_url_from_valid_product_uuid(self):
        product_id = "12345678-1234-1234-1234-123456789abc"
        rows = parse_torob([{"random_key": product_id, "name1": "محصول دارای شناسه معتبر"}],
                           observed_at=OBSERVED_AT)
        self.assertEqual(rows[0].source_url, f"https://torob.com/p/{product_id}/")

    def test_prefixes_torob_relative_product_url(self):
        product_id = "12345678-1234-1234-1234-123456789abc"
        rows = parse_torob([{"random_key": product_id, "name1": "محصول آزمایشی",
                             "web_client_absolute_url": f"/p/{product_id}/"}], observed_at=OBSERVED_AT)
        self.assertEqual(rows[0].source_url, f"https://torob.com/p/{product_id}/")

    def test_does_not_invent_url_from_non_uuid_product_key(self):
        rows = parse_torob([{"random_key": "not-a-uuid", "name1": "محصول بدون لینک"}],
                           observed_at=OBSERVED_AT)
        self.assertIsNone(rows[0].source_url)
        self.assertIn("missing_source_url", rows[0].quality.issues)

    def test_invalid_result_shape_is_rejected(self):
        with self.assertRaises(TorobRequestError):
            parse_torob({"results": ["not-an-object"]}, observed_at=OBSERVED_AT)

    def test_naive_timestamp_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_torob([], observed_at=datetime(2026, 12, 7))

    @patch("meverd_market_intelligence.collectors.torob.urlopen")
    def test_http_490_exposes_status_and_short_diagnostic(self, mock_urlopen):
        from io import BytesIO
        error = HTTPError("https://torob.test", 490, "provider gate", {}, BytesIO(b'blocked'))
        mock_urlopen.side_effect = error
        with self.assertRaises(TorobRequestError) as caught:
            TorobClient().sellers("product-key")
        self.assertEqual(caught.exception.status_code, 490)
        self.assertIn("blocked", str(caught.exception))

    @patch("meverd_market_intelligence.collectors.torob.urlopen")
    def test_client_fetches_multiple_pages_and_keeps_all_results(self, mock_urlopen):
        first = [{"random_key": f"a{i}", "name1": f"کالا {i}"} for i in range(5)]
        second = [{"random_key": f"b{i}", "name1": f"کالای بیشتر {i}"} for i in range(2)]
        mock_urlopen.side_effect = [Response({"results": first}), Response({"results": second})]
        client = TorobClient()
        rows = client.search("چسب", page_size=5, max_pages=10)
        self.assertEqual(len(rows), 7)
        self.assertEqual(client.last_search_meta["pages_fetched"], 2)
        self.assertEqual(client.last_search_meta["termination_reason"], "short_page")
        self.assertEqual(mock_urlopen.call_count, 2)
        self.assertIn(SEARCH_URL, mock_urlopen.call_args_list[0].args[0].full_url)
        self.assertIn("page=0", mock_urlopen.call_args_list[0].args[0].full_url)
        self.assertIn("page=1", mock_urlopen.call_args_list[1].args[0].full_url)

    @patch("meverd_market_intelligence.collectors.torob.urlopen")
    def test_client_stops_when_server_repeats_a_page(self, mock_urlopen):
        page = {"results": [{"random_key": "same", "name1": "یک کالا"}]}
        mock_urlopen.side_effect = [Response(page), Response(page)]
        client = TorobClient()
        rows = client.search("چسب", page_size=1, max_pages=10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(client.last_search_meta["termination_reason"], "repeated_page")
        self.assertEqual(mock_urlopen.call_count, 2)


if __name__ == "__main__":
    unittest.main()
