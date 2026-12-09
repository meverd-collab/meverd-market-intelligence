from datetime import datetime, timezone
import unittest
from unittest.mock import patch
from urllib.parse import urlparse, parse_qs

from meverd_market_intelligence.collectors.nestapi import (
    ENDPOINTS,
    NestApiClient,
    SourceRequestError,
    parse_basalam,
    parse_digikala,
)
from meverd_market_intelligence.models import EvidenceType, Source


OBSERVED_AT = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)


class NestApiAdapterTests(unittest.TestCase):
    def test_only_digikala_and_basalam_are_configured(self):
        self.assertEqual(set(ENDPOINTS), {"digikala", "basalam"})
        with self.assertRaises(ValueError):
            NestApiClient().search("divar", "چسب")

    def test_digikala_mapping(self):
        payload = {
            "success": True,
            "data": [{
                "id": 22068026,
                "title_fa": "چسب پهن نمونه",
                "image": "https://images.example/item.jpg",
                "is_available": True,
                "price": {"toman": 450000, "rial": 4500000, "formatted": "۴۵۰٬۰۰۰ تومان"},
                "seller": {"title": "فروشنده نمونه", "rating": 83},
                "url": "https://www.digikala.com/product/dkp-22068026/",
            }],
        }
        rows = parse_digikala(payload, observed_at=OBSERVED_AT)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.source, Source.DIGIKALA)
        self.assertEqual(row.product["title"], "چسب پهن نمونه")
        self.assertEqual(row.price.amount, 450000)
        self.assertEqual(row.price.currency, "IRT")
        self.assertEqual(row.evidence_type, EvidenceType.ASKING_PRICE)
        self.assertEqual(row.availability, "available")
        self.assertEqual(row.source_record_id, "22068026")

    def test_same_source_id_with_different_payloads_gets_distinct_observation_ids(self):
        payload = {"success": True, "data": [
            {"id": 77, "title_fa": "عنوان اول", "is_available": True},
            {"id": 77, "title_fa": "عنوان دوم", "is_available": False},
        ]}
        rows = parse_digikala(payload, observed_at=OBSERVED_AT)
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0].observation_id, rows[1].observation_id)
        self.assertEqual(rows[0].source_record_id, rows[1].source_record_id)

    def test_basalam_mapping_and_unknown_currency(self):
        payload = {
            "success": True,
            "data": {"products": [{
                "id": 3124274,
                "title": "چسب پهن ۵ سانتی",
                "price": 215000,
                "price_formatted": "۲۱۵٬۰۰۰ تومان",
                "is_available": True,
                "vendor": {"id": 169086, "name": "فروشنده", "city": "تبریز"},
            }]},
        }
        rows = parse_basalam(payload, observed_at=OBSERVED_AT)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.source, Source.BASALAM)
        self.assertEqual(row.price.amount, 215000)
        self.assertEqual(row.price.currency, "IRT")
        self.assertEqual(row.seller["city"], "تبریز")
        self.assertIsNone(row.source_url)
        self.assertIn("missing_source_url", row.quality.issues)

    @patch("meverd_market_intelligence.collectors.nestapi.urlopen")
    def test_digikala_client_sends_documented_page_and_limit(self, mock_urlopen):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, size):
                return b'{"success":true,"data":[]}'

        mock_urlopen.return_value = Response()
        NestApiClient().search("digikala", "چسب", limit=20, page=3)
        request = mock_urlopen.call_args.args[0]
        params = parse_qs(urlparse(request.full_url).query)
        self.assertEqual(params["page"], ["3"])
        self.assertEqual(params["limit"], ["20"])

    @patch("meverd_market_intelligence.collectors.nestapi.urlopen")
    def test_basalam_client_sends_page_parameter(self, mock_urlopen):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, size):
                return b'{"success":true,"data":{"products":[]}}'

        mock_urlopen.return_value = Response()
        NestApiClient().search("basalam", "چسب", page=4)
        request = mock_urlopen.call_args.args[0]
        params = parse_qs(urlparse(request.full_url).query)
        self.assertEqual(params["page"], ["4"])

    def test_non_success_envelope_is_rejected(self):
        with self.assertRaises(SourceRequestError):
            parse_digikala({"success": False, "error": {"code": "FORBIDDEN"}})

    def test_invalid_basalam_shape_is_rejected(self):
        with self.assertRaises(SourceRequestError):
            parse_basalam({"success": True, "data": []})

    def test_naive_observation_time_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_digikala({"success": True, "data": []}, observed_at=datetime(2026, 12, 7))


if __name__ == "__main__":
    unittest.main()
