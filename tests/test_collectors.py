from datetime import datetime, timezone
import json
import unittest
from unittest.mock import patch

from meverd_market_intelligence.collectors.nestapi import (
    ENDPOINTS, NestApiClient, SourceRequestError, parse_basalam, parse_digikala,
)
from meverd_market_intelligence.models import EvidenceType, Source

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


class NestApiAdapterTests(unittest.TestCase):
    def test_only_digikala_and_basalam_are_configured(self):
        self.assertEqual(set(ENDPOINTS), {"digikala", "basalam"})
        with self.assertRaises(ValueError):
            NestApiClient().search("divar", "چسب")

    def test_digikala_mapping(self):
        payload = {"success": True, "data": [{
            "id": 22068026, "title_fa": "چسب پهن نمونه",
            "image": "https://images.example/item.jpg", "is_available": True,
            "price": {"toman": 450000, "rial": 4500000, "formatted": "۴۵۰٬۰۰۰ تومان"},
            "seller": {"title": "فروشنده نمونه", "rating": 83},
            "url": "https://www.digikala.com/product/dkp-22068026/",
        }]}
        row = parse_digikala(payload, observed_at=OBSERVED_AT)[0]
        self.assertEqual(row.source, Source.DIGIKALA)
        self.assertEqual(row.product["title"], "چسب پهن نمونه")
        self.assertEqual(row.price.amount, 450000)
        self.assertEqual(row.price.currency, "IRT")
        self.assertEqual(row.evidence_type, EvidenceType.ASKING_PRICE)
        self.assertEqual(row.availability, "available")
        self.assertEqual(row.source_record_id, "22068026")

    def test_parser_keeps_all_digikala_results(self):
        payload = {"success": True, "data": [{"id": i, "title_fa": f"محصول {i}"} for i in range(31)]}
        self.assertEqual(len(parse_digikala(payload, observed_at=OBSERVED_AT)), 31)

    def test_same_source_id_with_different_payloads_gets_distinct_observation_ids(self):
        payload = {"success": True, "data": [
            {"id": 77, "title_fa": "عنوان اول", "is_available": True},
            {"id": 77, "title_fa": "عنوان دوم", "is_available": False},
        ]}
        rows = parse_digikala(payload, observed_at=OBSERVED_AT)
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0].observation_id, rows[1].observation_id)

    def test_basalam_mapping_and_unknown_currency(self):
        payload = {"success": True, "data": {"products": [{
            "id": 3124274, "title": "چسب پهن ۵ سانتی", "price": 215000,
            "price_formatted": "۲۱۵٬۰۰۰ تومان", "is_available": True,
            "vendor": {"id": 169086, "name": "فروشنده", "city": "تبریز"},
        }]}}
        row = parse_basalam(payload, observed_at=OBSERVED_AT)[0]
        self.assertEqual(row.source, Source.BASALAM)
        self.assertEqual(row.price.amount, 215000)
        self.assertEqual(row.price.currency, "IRT")
        self.assertEqual(row.seller["city"], "تبریز")
        self.assertIsNone(row.source_url)
        self.assertIn("missing_source_url", row.quality.issues)

    def test_non_success_envelope_is_rejected(self):
        with self.assertRaises(SourceRequestError):
            parse_digikala({"success": False, "error": {"code": "FORBIDDEN"}})

    def test_invalid_basalam_shape_is_rejected(self):
        with self.assertRaises(SourceRequestError):
            parse_basalam({"success": True, "data": []})

    def test_naive_observation_time_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_digikala({"success": True, "data": []}, observed_at=datetime(2026, 12, 7))

    @patch("meverd_market_intelligence.collectors.nestapi.urlopen")
    def test_http_422_preserves_provider_validation_detail(self, mock_urlopen):
        from io import BytesIO
        from urllib.error import HTTPError
        body = b'{"success":false,"error":{"code":"VALIDATION_ERROR","message":"page must be a positive integer"}}'
        mock_urlopen.side_effect = HTTPError("https://nestapi.test", 422, "validation", {}, BytesIO(body))
        with self.assertRaises(SourceRequestError) as caught:
            NestApiClient().search("basalam", "لواشک")
        self.assertEqual(caught.exception.status_code, 422)
        self.assertEqual(caught.exception.provider_code, "VALIDATION_ERROR")
        self.assertIn("positive integer", str(caught.exception))

    @patch("meverd_market_intelligence.collectors.nestapi.urlopen")
    def test_digikala_paginates_beyond_twenty_and_stops_on_short_page(self, mock_urlopen):
        page1 = [{"id": i, "title_fa": f"کالا {i}"} for i in range(20)]
        page2 = [{"id": 20, "title_fa": "کالای ۲۰"}]
        mock_urlopen.side_effect = [Response({"success": True, "data": page1}),
                                    Response({"success": True, "data": page2})]
        client = NestApiClient()
        rows = client.search("digikala", "چسب", max_pages=5)
        self.assertEqual(len(rows), 21)
        self.assertEqual(client.last_search_meta["pages_fetched"], 2)
        self.assertEqual(client.last_search_meta["termination_reason"], "short_page")
        self.assertIn("page=1", mock_urlopen.call_args_list[0].args[0].full_url)
        self.assertIn("page=2", mock_urlopen.call_args_list[1].args[0].full_url)

    @patch("meverd_market_intelligence.collectors.nestapi.urlopen")
    def test_basalam_paginates_until_empty_page(self, mock_urlopen):
        page1 = {"success": True, "data": {"products": [{"id": i, "title": f"کالا {i}"} for i in range(6)]}}
        empty = {"success": True, "data": {"products": []}}
        mock_urlopen.side_effect = [Response(page1), Response(empty)]
        client = NestApiClient()
        rows = client.search("basalam", "چسب", max_pages=5)
        self.assertEqual(len(rows), 6)
        self.assertEqual(client.last_search_meta["pages_fetched"], 2)
        self.assertEqual(client.last_search_meta["termination_reason"], "empty_page")

    @patch("meverd_market_intelligence.collectors.nestapi.urlopen")
    def test_basalam_stops_on_repeated_page(self, mock_urlopen):
        page = {"success": True, "data": {"products": [{"id": 1, "title": "یک کالا"}]}}
        mock_urlopen.side_effect = [Response(page), Response(page)]
        client = NestApiClient()
        rows = client.search("basalam", "چسب", max_pages=5)
        self.assertEqual(len(rows), 1)
        self.assertEqual(client.last_search_meta["termination_reason"], "repeated_page")


if __name__ == "__main__":
    unittest.main()
