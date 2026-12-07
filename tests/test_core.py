from datetime import datetime, timezone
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
            "source_url": "https://example.com/item/1"
        })
        self.assertEqual(item.price.amount, 125000)
        self.assertEqual(item.price.currency, "IRT")
        self.assertEqual(item.to_dict()["source"], "torob")

    def test_timezone_is_required(self):
        with self.assertRaises(ValueError):
            MarketObservation(
                observation_id="obs-2",
                source=Source.DIVAR,
                observed_at=datetime(2026, 12, 7),
                record_type=RecordType.CLASSIFIED_LISTING,
                evidence_type=EvidenceType.LISTING_PRESENCE,
                quality=Quality(),
                raw={"title": "sample"},
            )

    def test_quality_flags_missing_provenance(self):
        item = MarketObservation(
            observation_id="obs-3",
            source=Source.BASALAM,
            observed_at=datetime(2026, 12, 7, tzinfo=timezone.utc),
            record_type=RecordType.PRODUCT_LISTING,
            evidence_type=EvidenceType.LISTING_PRESENCE,
            quality=Quality(),
            raw={"title": "sample"},
        )
        result = assess_observation(item, now=datetime(2026, 12, 7, tzinfo=timezone.utc))
        self.assertIn("missing_source_reference", result.issues)

    def test_price_cannot_be_negative(self):
        with self.assertRaises(ValueError):
            Price(amount=-1, currency="IRT")


if __name__ == "__main__":
    unittest.main()
