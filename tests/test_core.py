from datetime import datetime, timezone
import math
import unittest

from meverd_market_intelligence import (
    EvidenceType,
    MarketObservation,
    Price,
    Quality,
    RecordType,
    Source,
    assess_observation,
    normalize_observation,
    normalize_title,
)


class CoreTests(unittest.TestCase):
    def make_observation(self, **overrides):
        values = {
            "observation_id": "obs-test",
            "source": Source.TOROB,
            "observed_at": datetime(2026, 12, 7, 10, tzinfo=timezone.utc),
            "record_type": RecordType.PRODUCT_LISTING,
            "evidence_type": EvidenceType.LISTING_PRESENCE,
            "quality": Quality(),
            "raw": {"title": "نمونه"},
            "source_url": "https://example.com/item/1",
        }
        values.update(overrides)
        return MarketObservation(**values)

    def test_persian_title_normalization(self):
        self.assertEqual(normalize_title("  كالا ۱۲۳ "), "کالا 123")

    def test_normalize_observation_preserves_asking_price(self):
        item = normalize_observation({
            "observation_id": "obs-1",
            "source": "torob",
            "observed_at": "2026-12-07T10:00:00+03:30",
            "record_type": "product_listing",
            "evidence_type": "asking_price",
            "price": {"amount": 125000, "currency": "IRT", "price_kind": "asking"},
            "quality": {"grade": "unrated", "issues": []},
            "raw": {"title": "نمونه"},
            "source_url": "https://example.com/item/1",
        })
        self.assertEqual(item.price.amount, 125000)
        self.assertEqual(item.price.currency, "IRT")
        self.assertEqual(item.to_dict()["source"], "torob")
        self.assertEqual(item.to_dict()["price"]["price_kind"], "asking")

    def test_timezone_is_required(self):
        with self.assertRaises(ValueError):
            self.make_observation(observed_at=datetime(2026, 12, 7))

    def test_quality_flags_missing_provenance(self):
        item = self.make_observation(source_url=None, source_record_id=None)
        result = assess_observation(item, now=datetime(2026, 12, 7, tzinfo=timezone.utc))
        self.assertIn("missing_source_reference", result.issues)
        self.assertEqual(result.grade, "D")

    def test_stale_observation_is_flagged(self):
        item = self.make_observation(observed_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        result = assess_observation(item, now=datetime(2026, 12, 7, tzinfo=timezone.utc))
        self.assertIn("stale_observation", result.issues)

    def test_future_observation_is_flagged(self):
        item = self.make_observation(observed_at=datetime(2026, 12, 10, tzinfo=timezone.utc))
        result = assess_observation(item, now=datetime(2026, 12, 7, tzinfo=timezone.utc))
        self.assertIn("observation_timestamp_in_future", result.issues)

    def test_negative_price_is_rejected(self):
        with self.assertRaises(ValueError):
            Price(amount=-1, currency="IRT")

    def test_non_finite_and_boolean_prices_are_rejected(self):
        for value in (math.nan, math.inf, -math.inf, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Price(amount=value, currency="IRT")

    def test_unknown_currency_is_explicit(self):
        self.assertEqual(Price(amount=100, currency="unknown").currency, "unknown")

    def test_verified_transaction_requires_verified_price_kind(self):
        item = self.make_observation(
            evidence_type=EvidenceType.VERIFIED_TRANSACTION,
            price=Price(amount=100, currency="IRT", price_kind="asking"),
        )
        result = assess_observation(item, now=datetime(2026, 12, 7, 10, tzinfo=timezone.utc))
        self.assertIn("transaction_evidence_not_verified_price", result.issues)

    def test_invalid_source_type_is_rejected(self):
        with self.assertRaises(ValueError):
            self.make_observation(source="torob")

    def test_quality_rejects_invalid_grade(self):
        with self.assertRaises(ValueError):
            Quality(grade="A+")


if __name__ == "__main__":
    unittest.main()
