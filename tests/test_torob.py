from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from meverd_market_intelligence.collectors.torob import (
    SEARCH_URL,
    TorobClient,
    TorobRequestError,
    parse_torob,
    parse_torob_sellers,
)
from meverd_market_intelligence.models import EvidenceType, RecordType, Source


OBSERVED_AT = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)


class TorobAdapterTests(unittest.TestCase):
    def test_maps_search_card_without_assuming_price_currency(self):
        payload = {"results": [{
            "random_key": "torob-product-key",
            "name1": "چسب پهن ۵ سانتی",
            "price": 357500,
            "web_client_absolute_url": "https://torob.com/p/12345678-1234-1234-1234-123456789abc/",
            "image": "https://images.example/tape.jpg",
        }]}
        rows = parse_torob(payload, observed_at=OBSERVED_AT)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.source, Source.TOROB)
        self.assertEqual(row.record_type, RecordType.SEARCH_RESULT)
        self.assertEqual(row.evidence_type, EvidenceType.LISTING_PRESENCE)
        self.assertEqual(row.source_record_id, "torob-product-key")
        self.assertEqual(row.product["title"], "چسب پهن ۵ سانتی")
        self.assertEqual(row.product["source_price_raw"], 357500)
        self.assertIsNone(row.price)
        self.assertIn("torob_search_price_currency_and_unit_unverified", row.quality.issues)

    def test_same_product_id_with_different_payloads_gets_distinct_observation_ids(self):
        rows = parse_torob({"results": [
            {"random_key": "same-product", "name1": "عنوان اول"},
            {"random_key": "same-product", "name1": "عنوان دوم"},
        ]}, observed_at=OBSERVED_AT)
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0].observation_id, rows[1].observation_id)
        self.assertEqual(rows[0].source_record_id, rows[1].source_record_id)

    def test_extracts_product_key_from_url_when_needed(self):
        rows = parse_torob([{
            "title": "محصول آزمایشی",
            "url": "https://torob.com/p/12345678-1234-1234-1234-123456789abc/",
        }], observed_at=OBSERVED_AT)
        self.assertEqual(rows[0].source_record_id, "12345678-1234-1234-1234-123456789abc")

    def test_builds_canonical_url_from_valid_product_uuid(self):
        product_id = "12345678-1234-1234-1234-123456789abc"
        rows = parse_torob([{
            "random_key": product_id,
            "name1": "محصول دارای شناسه معتبر",
        }], observed_at=OBSERVED_AT)
        self.assertEqual(rows[0].source_url, f"https://torob.com/p/{product_id}/")
        self.assertNotIn("missing_source_url", rows[0].quality.issues)

    def test_prefixes_torob_relative_product_url(self):
        product_id = "12345678-1234-1234-1234-123456789abc"
        rows = parse_torob([{
            "random_key": product_id,
            "name1": "محصول آزمایشی",
            "web_client_absolute_url": f"/p/{product_id}/",
        }], observed_at=OBSERVED_AT)
        self.assertEqual(rows[0].source_url, f"https://torob.com/p/{product_id}/")

    def test_does_not_invent_url_from_non_uuid_product_key(self):
        rows = parse_torob([{
            "random_key": "not-a-uuid",
            "name1": "محصول بدون لینک",
        }], observed_at=OBSERVED_AT)
        self.assertIsNone(rows[0].source_url)
        self.assertIn("missing_source_url", rows[0].quality.issues)

    def test_limits_results_to_five(self):
        payload = {"results": [{"random_key": str(i), "name1": f"کالا {i}"} for i in range(10)]}
        self.assertEqual(len(parse_torob(payload, observed_at=OBSERVED_AT, limit=5)), 5)

    def test_default_search_parser_preserves_all_returned_cards(self):
        payload = {"results": [{"random_key": str(i), "name1": f"کالا {i}"} for i in range(12)]}
        self.assertEqual(len(parse_torob(payload, observed_at=OBSERVED_AT)), 12)

    def test_default_seller_parser_preserves_all_returned_offers(self):
        payload = {"results": [
            {"shop_id": i, "shop_name": f"فروشگاه {i}", "price": 1000 + i}
            for i in range(60)
        ], "count": 60}
        rows = parse_torob_sellers(
            payload, product_id="product-1", product_title="کالا", observed_at=OBSERVED_AT
        )
        self.assertEqual(len(rows), 60)

    def test_invalid_result_shape_is_rejected(self):
        with self.assertRaises(TorobRequestError):
            parse_torob({"results": ["not-an-object"]}, observed_at=OBSERVED_AT)

    def test_naive_timestamp_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_torob([], observed_at=datetime(2026, 12, 7))

    @patch("meverd_market_intelligence.collectors.torob.urlopen")
    def test_client_uses_one_bounded_search_request(self, mock_urlopen):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, size):
                self.read_size = size
                return b'{"results":[{"random_key":"abc","name1":"\u0686\u0633\u0628"}]}'

        response = Response()
        mock_urlopen.return_value = response
        rows = TorobClient().search("چسب", limit=1)
        self.assertEqual(len(rows), 1)
        args, kwargs = mock_urlopen.call_args
        self.assertIn(SEARCH_URL, args[0].full_url)
        self.assertIn("size=1", args[0].full_url)
        self.assertEqual(kwargs["timeout"], 20.0)
        self.assertEqual(response.read_size, 1_000_001)
        mock_urlopen.assert_called_once()


if __name__ == "__main__":
    unittest.main()
