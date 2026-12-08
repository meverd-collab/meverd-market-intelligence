from datetime import datetime, timezone
import unittest

from meverd_market_intelligence import (
    EvidenceType, MarketObservation, Price, Quality, RecordType, Source,
)
from meverd_market_intelligence.price_normalization import compare_normalized_prices, normalize_comparable_price

STAMP = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)


def make_observation(
    title="چسب پهن ۵ سانتی ۹۰ یارد بسته ۶ رول",
    *,
    amount=120000,
    currency="IRT",
    original_text="۱۲۰۰۰۰ تومان",
    evidence=EvidenceType.ASKING_PRICE,
    price_kind="asking",
    availability="available",
):
    return MarketObservation(
        observation_id="price-test-1",
        source=Source.DIGIKALA,
        observed_at=STAMP,
        record_type=RecordType.PRODUCT_LISTING,
        evidence_type=evidence,
        quality=Quality(),
        raw={"price": amount, "title": title},
        source_record_id="sku-1",
        product={"title": title},
        price=Price(amount, currency, price_kind, original_text),
        availability=availability,
    )


class PriceNormalizationTests(unittest.TestCase):
    def test_toman_price_converts_to_rial_per_explicit_roll(self):
        result = normalize_comparable_price(make_observation(), confirmed_sku_id='SKU-TAPE-01')
        self.assertTrue(result["comparable"])
        self.assertEqual(result["normalized_currency"], "IRR")
        self.assertEqual(result["normalized_package_amount"], "1200000.0")
        self.assertEqual(result["package_quantity"], "6.0")
        self.assertEqual(result["sale_unit"], "roll")
        self.assertEqual(result["price_per_unit"], "200000.0")
        self.assertEqual(result["raw_amount"], 120000)
        self.assertEqual(result["raw_currency"], "IRT")

    def test_unknown_currency_can_be_resolved_only_from_explicit_text(self):
        item = make_observation(amount=350000, currency="unknown", original_text="۳۵۰۰۰۰ ریال")
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertTrue(result["comparable"])
        self.assertEqual(result["normalized_package_amount"], "350000.0")


    def test_conflicting_currency_field_and_display_text_are_blocked(self):
        item = make_observation(currency="IRT", original_text="۱۲۰۰۰۰ ریال")
        result = normalize_comparable_price(item, confirmed_sku_id="SKU-TAPE-01")
        self.assertFalse(result["comparable"])
        self.assertIn("currency_field_display_text_conflict", result["blockers"])

    def test_bare_unknown_currency_is_blocked(self):
        item = make_observation(currency="unknown", original_text="350000")
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertFalse(result["comparable"])
        self.assertIn("currency_unknown_or_unverified", result["blockers"])

    def test_human_sku_confirmation_is_required(self):
        result = normalize_comparable_price(make_observation(), confirmed_sku_id=None)
        self.assertIn("sku_identity_not_human_confirmed", result["blockers"])

    def test_similarity_candidate_is_not_enough_without_confirmation(self):
        result = normalize_comparable_price(make_observation(), confirmed_sku_id=None)
        self.assertFalse(result["comparable"])

    def test_generic_count_package_does_not_guess_sellable_unit(self):
        item = make_observation(title="چسب پهن ۵ سانتی بسته ۶ عددی")
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertIn("sale_unit_unknown_or_ambiguous", result["blockers"])

    def test_missing_package_quantity_blocks_comparison(self):
        item = make_observation(title="چسب پهن ۵ سانتی ۹۰ یارد")
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertIn("package_quantity_missing_or_invalid", result["blockers"])

    def test_unavailable_offer_is_blocked(self):
        item = make_observation(availability="unavailable")
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertIn("availability_not_confirmed_available", result["blockers"])

    def test_unknown_availability_is_blocked(self):
        item = make_observation(availability="unknown")
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertIn("availability_not_confirmed_available", result["blockers"])

    def test_listing_presence_without_asking_price_evidence_is_blocked(self):
        item = make_observation(evidence=EvidenceType.LISTING_PRESENCE)
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertIn("evidence_is_not_asking_price", result["blockers"])

    def test_verified_transaction_is_not_mixed_with_asking_price(self):
        item = make_observation(price_kind="transaction_verified")
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertIn("price_kind_not_asking", result["blockers"])

    def test_raw_observation_is_not_mutated(self):
        item = make_observation()
        before = item.to_dict()
        normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertEqual(item.to_dict(), before)

    def test_irr_amount_is_not_multiplied(self):
        item = make_observation(amount=1200000, currency="IRR", original_text="۱۲۰۰۰۰۰ ریال")
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertEqual(result["normalized_package_amount"], "1200000.0")
        self.assertEqual(result["price_per_unit"], "200000.0")


    def test_comparison_requires_same_confirmed_sku_and_unit(self):
        left = normalize_comparable_price(make_observation(amount=120000), confirmed_sku_id="SKU-TAPE-01")
        right = normalize_comparable_price(make_observation(amount=150000), confirmed_sku_id="SKU-TAPE-01")
        result = compare_normalized_prices(left, right)
        self.assertTrue(result["comparable"])
        self.assertEqual(result["absolute_difference"], "50000.0")
        self.assertEqual(result["lower_asking_price_observation"], "price-test-1")

    def test_comparison_blocks_different_confirmed_sku_ids(self):
        left = normalize_comparable_price(make_observation(), confirmed_sku_id="SKU-A")
        right = normalize_comparable_price(make_observation(), confirmed_sku_id="SKU-B")
        result = compare_normalized_prices(left, right)
        self.assertFalse(result["comparable"])
        self.assertIn("confirmed_sku_id_mismatch", result["blockers"])

    def test_comparison_blocks_different_sale_units(self):
        left = normalize_comparable_price(make_observation(), confirmed_sku_id="SKU-A")
        right = normalize_comparable_price(
            make_observation(title="چسب پهن ۵ سانتی ۹۰ یارد بسته ۶ برگ"),
            confirmed_sku_id="SKU-A",
        )
        result = compare_normalized_prices(left, right)
        self.assertFalse(result["comparable"])
        self.assertIn("sale_unit_mismatch", result["blockers"])

    def test_toman_marker_can_be_parsed_from_persian_digits(self):
        item = make_observation(currency="unknown", original_text="۱۲۰۰۰۰ تومن")
        result = normalize_comparable_price(item, confirmed_sku_id='SKU-TAPE-01')
        self.assertTrue(result["comparable"])
        self.assertEqual(result["normalized_package_amount"], "1200000.0")


if __name__ == "__main__":
    unittest.main()
