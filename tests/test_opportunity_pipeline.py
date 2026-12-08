from datetime import datetime, timedelta, timezone
import unittest

from meverd_market_intelligence import (
    EvidenceType, MarketObservation, Price, Quality, RecordType, Source,
    build_opportunity_review_report,
)

NOW = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)
REVIEW = {
    "status": "confirmed",
    "confirmed_sku_id": "sku-tape-001",
    "reviewer_reference": "review-42",
    "rationale": "Brand, dimensions, and six-roll package verified by a human reviewer.",
}


def observation(oid, source, seller):
    return MarketObservation(
        observation_id=oid, source=Source(source),
        observed_at=NOW - timedelta(days=1),
        record_type=RecordType.PRODUCT_LISTING,
        evidence_type=EvidenceType.ASKING_PRICE, quality=Quality("B"),
        raw={"fixture": oid}, source_record_id=oid,
        source_url=f"https://example.test/{oid}",
        product={"title": "چسب پهن ۵ سانتی ۹۰ یارد بسته ۶ رول", "brand": "Johnson", "model": "JB-6"},
        seller={"name": seller}, price=Price(120000, "IRT", "asking", "۱۲۰۰۰۰ تومان"),
        availability="available",
    )


class OpportunityPipelineTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            observation("torob-1", "torob", "seller-a"),
            observation("digikala-1", "digikala", "seller-b"),
            observation("basalam-1", "basalam", "seller-c"),
        ]

    def reviewed_group(self, ids=None):
        return {"observation_ids": ids or [item.observation_id for item in self.items],
                "decision": REVIEW}

    def test_pipeline_connects_identity_price_history_and_ranked_signal(self):
        report = build_opportunity_review_report(
            self.items, reviewed_groups=[self.reviewed_group()], as_of=NOW,
        )
        self.assertEqual(report["report_schema_version"], "opportunity-review-report-v1")
        self.assertEqual(report["input_summary"]["observation_count"], 3)
        self.assertEqual(report["price_normalization"]["comparable_quote_count"], 3)
        self.assertEqual(report["observation_history"]["listing_count"], 3)
        self.assertEqual(len(report["ranked_candidates"]), 1)
        candidate = report["ranked_candidates"][0]
        self.assertEqual(candidate["rank"], 1)
        self.assertEqual(candidate["readiness_score"], 100)
        self.assertEqual(candidate["score_type"], "evidence_readiness_not_profitability")
        self.assertIsNone(candidate["unit_economics"])
        self.assertEqual(candidate["demand_assessment"]["level"], "unknown")

    def test_unreviewed_observations_are_not_grouped_or_price_compared(self):
        report = build_opportunity_review_report(self.items, as_of=NOW)
        self.assertEqual(len(report["candidates"]), 3)
        self.assertEqual(report["price_normalization"]["comparable_quote_count"], 0)
        self.assertTrue(all(c["next_action"] == "human_review" for c in report["candidates"]))

    def test_pairwise_identity_suggestions_are_cross_source_and_not_confirmation(self):
        report = build_opportunity_review_report(self.items, as_of=NOW)
        pairs = report["identity_review"]["pairwise_suggestions"]
        self.assertEqual(pairs["eligible_pair_count"], 3)
        self.assertEqual(pairs["evaluated_pair_count"], 3)
        self.assertTrue(all(pair["comparison"]["human_confirmation_required"] for pair in pairs["pairs"]))

    def test_pairwise_work_is_bounded_and_truncation_is_explicit(self):
        report = build_opportunity_review_report(self.items, as_of=NOW, max_identity_pairs=1)
        pairs = report["identity_review"]["pairwise_suggestions"]
        self.assertEqual(pairs["evaluated_pair_count"], 1)
        self.assertTrue(pairs["truncated"])
        self.assertEqual(pairs["eligible_pair_count"], 3)

    def test_overlapping_review_groups_are_rejected(self):
        groups = [
            self.reviewed_group(["torob-1", "digikala-1"]),
            {"observation_ids": ["digikala-1", "basalam-1"],
             "decision": {**REVIEW, "confirmed_sku_id": "sku-other"}},
        ]
        with self.assertRaisesRegex(ValueError, "multiple_reviewed_groups"):
            build_opportunity_review_report(self.items, reviewed_groups=groups, as_of=NOW)

    def test_review_group_requires_reviewer_reference_and_rationale(self):
        group = {"observation_ids": ["torob-1"], "decision": {**REVIEW, "reviewer_reference": ""}}
        with self.assertRaisesRegex(ValueError, "reviewer_and_rationale"):
            build_opportunity_review_report(self.items, reviewed_groups=[group], as_of=NOW)

    def test_review_group_cannot_reference_unknown_observation(self):
        group = self.reviewed_group(["not-present"])
        with self.assertRaisesRegex(ValueError, "unknown_observation"):
            build_opportunity_review_report(self.items, reviewed_groups=[group], as_of=NOW)

    def test_duplicate_sku_review_groups_are_rejected(self):
        groups = [self.reviewed_group(["torob-1"]), self.reviewed_group(["digikala-1"])]
        with self.assertRaisesRegex(ValueError, "multiple_review_groups"):
            build_opportunity_review_report(self.items, reviewed_groups=groups, as_of=NOW)

    def test_report_is_deterministic_for_reordered_inputs(self):
        group = self.reviewed_group()
        left = build_opportunity_review_report(self.items, reviewed_groups=[group], as_of=NOW)
        right = build_opportunity_review_report(list(reversed(self.items)), reviewed_groups=[group], as_of=NOW)
        self.assertEqual(left, right)

    def test_duplicate_observation_id_with_conflicting_payload_is_rejected(self):
        conflicting = observation("torob-1", "torob", "different-seller")
        with self.assertRaisesRegex(ValueError, "observation_id_collision"):
            build_opportunity_review_report([self.items[0], conflicting], as_of=NOW)

    def test_timezone_is_required_even_for_empty_input(self):
        with self.assertRaisesRegex(ValueError, "timezone_aware"):
            build_opportunity_review_report([], as_of=datetime(2026, 12, 8))


if __name__ == "__main__":
    unittest.main()
