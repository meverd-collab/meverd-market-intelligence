from datetime import datetime, timezone
import unittest
from meverd_market_intelligence import EvidenceType, MarketObservation, Quality, RecordType, Source
from meverd_market_intelligence.sku_identity import compare_sku_identity, extract_sku_identity

STAMP = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)

def observation(source, title, observation_id, **fields):
    return MarketObservation(observation_id=observation_id, source=source, observed_at=STAMP,
        record_type=RecordType.PRODUCT_LISTING, evidence_type=EvidenceType.LISTING_PRESENCE,
        quality=Quality(), raw={"title":title}, product={"title":title, **fields})

class SkuIdentityTests(unittest.TestCase):
    def test_extracts_persian_dimensions_and_package(self):
        row=observation(Source.TOROB,"چسب پهن ۵ سانتی ۹۰ یارد بسته ۶ عددی","t1")
        item=extract_sku_identity(row)
        self.assertEqual(item["product_family"],"adhesive_tape_wide")
        self.assertEqual(item["dimensions"],[{"value":"5","unit":"cm"},{"value":"90","unit":"yd"}])
        self.assertEqual(item["package"],{"quantity":"6","unit":"count"})

    def test_metadata_brand_and_model(self):
        item=extract_sku_identity(observation(Source.DIGIKALA,"چسب پهن ۵ سانتی","d1",brand="Johnson",model="JB-6"))
        self.assertEqual(item["brand"],"johnson")
        self.assertEqual(item["model"],"jb-6")

    def test_explicit_brand_and_model_labels(self):
        item=extract_sku_identity(observation(Source.BASALAM,"چسب پهن برند جانسون مدل JB-6 عرض ۵ سانتی","b1"))
        self.assertEqual(item["brand"],"جانسون")
        self.assertEqual(item["model"],"jb-6")

    def test_package_conflict_blocks_strong_candidate(self):
        result=compare_sku_identity(observation(Source.TOROB,"چسب پهن ۵ سانتی بسته ۶ عددی","t2"),
            observation(Source.BASALAM,"چسب پهن ۵ سانتی بسته ۱۲ عددی","b2"))
        self.assertIn("package_conflict",result["conflicts"])
        self.assertEqual(result["status"],"rejected_conflict")
        self.assertFalse(result["auto_confirmed"])

    def test_dimension_conflict(self):
        result=compare_sku_identity(observation(Source.TOROB,"چسب پهن ۵ سانتی","t3"),
            observation(Source.DIGIKALA,"چسب پهن ۱۰ سانتی","d3"))
        self.assertIn("dimensions_conflict",result["conflicts"])

    def test_missing_attributes_require_review(self):
        result=compare_sku_identity(observation(Source.TOROB,"چسب پهن ۵ سانتی","t4"),
            observation(Source.DIGIKALA,"چسب پهن ۵ سانتی","d4"))
        self.assertEqual(result["status"],"manual_review_required")
        self.assertIn("brand",result["missing_attributes"])
        self.assertIsNone(result["identity_fingerprint"])

    def test_complete_explicit_attributes_are_candidate_not_confirmed(self):
        left=observation(Source.TOROB,"چسب پهن ۵ سانتی بسته ۶ عددی","t5",brand="Johnson",model="JB-6")
        right=observation(Source.BASALAM,"چسب پهن ۵ سانتی بسته ۶ عددی","b5",brand="Johnson",model="JB-6")
        result=compare_sku_identity(left,right)
        self.assertEqual(result["status"],"strong_sku_candidate_for_human_review")
        self.assertTrue(result["human_confirmation_required"])
        self.assertFalse(result["auto_confirmed"])
        self.assertFalse(result["source_records_merged"])
        self.assertIsNotNone(result["identity_fingerprint"])

    def test_variant_conflict(self):
        result=compare_sku_identity(observation(Source.TOROB,"چسب پهن شفاف ۵ سانتی","t6"),
            observation(Source.BASALAM,"چسب پهن مات ۵ سانتی","b6"))
        self.assertIn("variants_conflict",result["conflicts"])

    def test_same_source_not_cross_market_candidate(self):
        result=compare_sku_identity(observation(Source.TOROB,"چسب پهن ۵ سانتی","t7"),
            observation(Source.TOROB,"چسب پهن ۵ سانتی","t8"))
        self.assertEqual(result["status"],"same_source_not_cross_market_candidate")

    def test_source_observations_are_not_mutated(self):
        left=observation(Source.TOROB,"چسب پهن ۵ سانتی","t9")
        right=observation(Source.BASALAM,"چسب پهن ۵ سانتی","b9")
        before=left.to_dict()
        compare_sku_identity(left,right)
        self.assertEqual(left.to_dict(),before)


    def test_variant_known_on_only_one_side_requires_review(self):
        left=observation(Source.TOROB,"چسب پهن شفاف ۵ سانتی بسته ۶ عددی","t10",brand="Johnson",model="JB-6")
        right=observation(Source.BASALAM,"چسب پهن ۵ سانتی بسته ۶ عددی","b10",brand="Johnson",model="JB-6")
        result=compare_sku_identity(left,right)
        self.assertEqual(result["status"],"manual_review_required")
        self.assertIn("variants",result["missing_attributes"])


    def test_candidate_fingerprint_is_independent_of_pair_order(self):
        left=observation(Source.TOROB,"چسب پهن ۵ سانتی بسته ۶ عددی","t11",brand="Johnson",model="JB-6")
        right=observation(Source.BASALAM,"چسب پهن ۵ سانتی بسته ۶ عددی","b11",brand="Johnson",model="JB-6")
        forward=compare_sku_identity(left,right)
        reverse=compare_sku_identity(right,left)
        self.assertEqual(forward["identity_fingerprint"],reverse["identity_fingerprint"])

    def test_partial_variant_overlap_still_flags_difference(self):
        left=observation(Source.TOROB,"چسب پهن شفاف ضخیم ۵ سانتی بسته ۶ عددی","t12",brand="Johnson",model="JB-6")
        right=observation(Source.BASALAM,"چسب پهن شفاف نازک ۵ سانتی بسته ۶ عددی","b12",brand="Johnson",model="JB-6")
        result=compare_sku_identity(left,right)
        self.assertIn("variants_conflict",result["conflicts"])
        self.assertEqual(result["status"],"rejected_conflict")

if __name__ == "__main__":
    unittest.main()
