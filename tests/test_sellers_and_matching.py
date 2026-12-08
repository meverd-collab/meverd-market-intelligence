from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from meverd_market_intelligence import (
    EvidenceType, MarketObservation, Price, Quality, RecordType, Source,
    compare_product_pair, match_across_sources,
)
from meverd_market_intelligence.matching import query_relevance
from meverd_market_intelligence.collectors.torob import (
    SELLERS_URL, TorobClient, TorobRequestError, parse_torob_sellers,
)


STAMP = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)


def observation(source, title, observation_id, price=None):
    return MarketObservation(
        observation_id=observation_id,
        source=source,
        source_record_id=observation_id,
        observed_at=STAMP,
        record_type=RecordType.PRODUCT_LISTING,
        evidence_type=EvidenceType.LISTING_PRESENCE,
        quality=Quality(),
        raw={"title": title},
        product={"title": title},
        price=price,
    )


class TorobSellerTests(unittest.TestCase):
    def test_seller_price_keeps_unknown_currency_and_raw_value(self):
        rows = parse_torob_sellers(
            {"count": 12, "results": [{
                "shop_id": 321,
                "shop_name": "فروشگاه نمونه",
                "price": 215000,
                "availability": True,
                "is_price_unreliable": False,
            }]},
            product_id="torob-key",
            product_title="چسب پهن ۵ سانتی",
            observed_at=STAMP,
        )
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.source, Source.TOROB)
        self.assertEqual(row.record_type, RecordType.PRODUCT_LISTING)
        self.assertEqual(row.seller["name"], "فروشگاه نمونه")
        self.assertEqual(row.price.amount, 215000)
        self.assertEqual(row.price.currency, "unknown")
        self.assertEqual(row.price.price_kind, "asking")
        self.assertEqual(row.product["seller_offer_count_reported"], 12)
        self.assertEqual(row.availability, "available")
        self.assertIn("torob_seller_price_currency_and_unit_unverified", row.quality.issues)

    def test_seller_parser_caps_rows_and_preserves_unavailable(self):
        payload = {"results": [
            {"shop_name": f"shop-{i}", "price": i + 100, "availability": False}
            for i in range(8)
        ]}
        rows = parse_torob_sellers(payload, product_id="key", limit=3, observed_at=STAMP)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row.availability == "unavailable" for row in rows))

    def test_invalid_seller_row_is_rejected(self):
        with self.assertRaises(TorobRequestError):
            parse_torob_sellers({"results": ["bad"]}, product_id="key", observed_at=STAMP)

    @patch("meverd_market_intelligence.collectors.torob.urlopen")
    def test_seller_client_makes_one_bounded_request(self, mock_urlopen):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, size):
                self.read_size = size
                return b'{"count":1,"results":[{"shop_id":1,"shop_name":"shop","price":100}]}'

        response = Response()
        mock_urlopen.return_value = response
        rows = TorobClient().sellers("product-key", product_title="کالا", limit=1)
        self.assertEqual(len(rows), 1)
        args, kwargs = mock_urlopen.call_args
        self.assertIn(SELLERS_URL, args[0].full_url)
        self.assertIn("prk=product-key", args[0].full_url)
        self.assertEqual(kwargs["timeout"], 20.0)
        self.assertEqual(response.read_size, 1_000_001)
        mock_urlopen.assert_called_once()


class CrossSourceMatchingTests(unittest.TestCase):
    def test_near_identical_cross_source_titles_are_candidate_not_auto_merged(self):
        left = observation(Source.TOROB, "چسب پهن ۵ سانتی", "torob-1")
        right = observation(Source.DIGIKALA, "چسب پهن عرض 5 سانتی متر", "dk-1")
        result = compare_product_pair(left, right)
        self.assertEqual(result["status"], "high_confidence_candidate")
        self.assertFalse(result["auto_merged"])
        self.assertTrue(result["identity_match_candidate"])
        self.assertFalse(result["price_comparison_allowed"])

    def test_torob_tape_synonym_can_match_persian_marketplace_wording(self):
        left = observation(Source.TOROB, "چسب نواری ۵ سانتی", "torob-tape")
        right = observation(Source.BASALAM, "چسب پهن عرض ۵ سانتی", "basalam-tape")
        result = compare_product_pair(left, right)
        self.assertEqual(result["status"], "high_confidence_candidate")
        self.assertFalse(result["auto_merged"])

    def test_query_relevance_recognizes_tape_synonym(self):
        row = observation(Source.TOROB, "چسب نواری ۵ سانتی", "torob-query")
        result = query_relevance("چسب پهن", row)
        self.assertEqual(result["status"], "high")
        self.assertEqual(result["score"], 1.0)

    def test_query_relevance_flags_unrelated_glue_product_as_partial(self):
        row = observation(Source.DIGIKALA, "چسب چوب شفاف پیوند", "digikala-wood-glue")
        result = query_relevance("چسب پهن", row)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["score"], 0.5)

    def test_numeric_specification_conflict_rejects_match(self):
        left = observation(Source.TOROB, "چسب پهن ۵ سانتی", "torob-2")
        right = observation(Source.BASALAM, "چسب پهن ۱۰ سانتی", "bs-2")
        result = compare_product_pair(left, right)
        self.assertEqual(result["status"], "rejected_conflict")
        self.assertIn("numeric_specification_conflict", result["conflicts"])
        self.assertFalse(result["price_comparison_allowed"])

    def test_missing_specification_on_one_side_blocks_candidate(self):
        left = observation(Source.TOROB, "چسب پهن ۵ سانتی", "torob-spec")
        right = observation(Source.DIGIKALA, "چسب پهن", "dk-no-spec")
        result = compare_product_pair(left, right)
        self.assertEqual(result["status"], "rejected_conflict")
        self.assertIn("specification_missing_on_one_side", result["conflicts"])

    def test_color_conflict_rejects_match(self):
        left = observation(Source.TOROB, "چسب پهن قرمز ۵ سانتی", "torob-3")
        right = observation(Source.BASALAM, "چسب پهن شفاف ۵ سانتی", "bs-3")
        result = compare_product_pair(left, right)
        self.assertIn("color_variant_conflict", result["conflicts"])

    def test_same_source_is_not_cross_market_match(self):
        left = observation(Source.TOROB, "چسب پهن ۵ سانتی", "torob-4")
        right = observation(Source.TOROB, "چسب پهن ۵ سانتی", "torob-5")
        self.assertEqual(compare_product_pair(left, right)["status"], "same_source_not_cross_market_match")

    def test_price_comparison_requires_same_verified_currency(self):
        left = observation(
            Source.DIGIKALA, "چسب پهن ۵ سانتی", "dk-price",
            Price(150000, "IRT", "asking"),
        )
        right = observation(
            Source.BASALAM, "چسب پهن ۵ سانتی", "bs-price",
            Price(160000, "IRT", "asking"),
        )
        result = compare_product_pair(left, right)
        self.assertTrue(result["identity_match_candidate"])
        self.assertTrue(result["price_comparison_allowed"])

    def test_unknown_currency_blocks_price_comparison(self):
        left = observation(
            Source.TOROB, "چسب پهن ۵ سانتی", "t-price",
            Price(150000, "unknown", "asking"),
        )
        right = observation(
            Source.BASALAM, "چسب پهن ۵ سانتی", "b-price",
            Price(160000, "IRT", "asking"),
        )
        self.assertFalse(compare_product_pair(left, right)["price_comparison_allowed"])

    def test_batch_match_only_compares_different_sources(self):
        rows = [
            observation(Source.TOROB, "چسب پهن ۵ سانتی", "t1"),
            observation(Source.DIGIKALA, "چسب پهن ۵ سانتی", "d1"),
            observation(Source.BASALAM, "چسب پهن ۵ سانتی", "b1"),
        ]
        results = match_across_sources(rows)
        self.assertEqual(len(results), 3)
        self.assertTrue(all(not item["auto_merged"] for item in results))


if __name__ == "__main__":
    unittest.main()
