from datetime import datetime, timedelta, timezone
import unittest

from meverd_market_intelligence import (
    EvidenceType, MarketObservation, Price, Quality, RecordType, Source,
    evaluate_opportunity, rank_opportunities,
)

NOW = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)
REVIEW = {
    "status": "confirmed",
    "confirmed_sku_id": "sku-reviewed-001",
    "reviewer_reference": "review-ticket-17",
    "rationale": "Brand, width, length and pack count visually verified by reviewer.",
}


def obs(oid, source, *, days_ago=1, seller=None, source_id=None, amount=1000):
    return MarketObservation(
        observation_id=oid, source=Source(source),
        observed_at=NOW - timedelta(days=days_ago),
        record_type=RecordType.PRODUCT_LISTING,
        evidence_type=EvidenceType.ASKING_PRICE,
        quality=Quality("B"),
        raw={"fixture": oid},
        source_record_id=source_id or oid,
        source_url=f"https://example.test/{oid}",
        product={"title": "چسب پهن ۵ سانتی متر ۹۰ یارد"},
        seller={"name": seller} if seller else None,
        price=Price(amount, "IRR", "asking", f"{amount} ریال"),
        availability="available",
    )


def quote(oid, amount, *, sku="sku-reviewed-001", unit="roll"):
    return {
        "comparable": True, "blockers": [], "observation_id": oid,
        "confirmed_sku_id": sku, "normalized_currency": "IRR",
        "sale_unit": unit, "price_per_unit": str(amount),
    }


class OpportunitySignalTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            obs("o1", "torob", seller="seller-a", amount=1000),
            obs("o2", "digikala", seller="seller-b", amount=1200),
        ]
        self.quotes = [quote("o1", 1000), quote("o2", 1200)]

    def test_strong_evidence_readiness_does_not_claim_profit(self):
        result = evaluate_opportunity(self.items, self.quotes, review_decision=REVIEW, as_of=NOW)
        self.assertEqual(result["readiness_score"], 100)
        self.assertEqual(result["score_type"], "evidence_readiness_not_profitability")
        self.assertIsNone(result["unit_economics"])
        self.assertEqual(result["demand_assessment"]["level"], "unknown")
        self.assertEqual(result["next_action"], "investigate")

    def test_identity_confirmation_requires_reviewer_reference_and_rationale(self):
        weak_review = {**REVIEW, "reviewer_reference": ""}
        result = evaluate_opportunity(self.items, self.quotes, review_decision=weak_review, as_of=NOW)
        self.assertFalse(result["identity"]["confirmed"])
        self.assertEqual(result["readiness_score"], 60)
        self.assertEqual(result["next_action"], "human_review")
        self.assertIsNone(result["price_summary"])

    def test_quotes_must_belong_to_candidate_observations(self):
        result = evaluate_opportunity(
            self.items, [quote("not-in-candidate", 1000), quote("o2", 1200)],
            review_decision=REVIEW, as_of=NOW,
        )
        self.assertIn("quote_observation_not_in_candidate_evidence", result["rejected_quote_reasons"])
        self.assertIsNone(result["price_summary"])

    def test_quotes_must_use_same_reviewed_sku(self):
        result = evaluate_opportunity(
            self.items, [quote("o1", 1000), quote("o2", 1200, sku="other")],
            review_decision=REVIEW, as_of=NOW,
        )
        self.assertIsNone(result["price_summary"])
        self.assertIn("quote_confirmed_sku_id_mismatch", result["rejected_quote_reasons"])

    def test_duplicate_quote_for_same_observation_is_not_double_counted(self):
        result = evaluate_opportunity(
            self.items, [quote("o1", 1000), quote("o1", 1000), quote("o2", 1200)],
            review_decision=REVIEW, as_of=NOW,
        )
        self.assertEqual(result["price_summary"]["comparable_quote_count"], 2)
        self.assertIn("duplicate_quote_for_observation", result["rejected_quote_reasons"])

    def test_quotes_must_share_same_sale_unit(self):
        result = evaluate_opportunity(
            self.items, [quote("o1", 1000), quote("o2", 1200, unit="piece")],
            review_decision=REVIEW, as_of=NOW,
        )
        self.assertIsNone(result["price_summary"])
        self.assertEqual(result["next_action"], "investigate")

    def test_stale_evidence_is_monitor_not_investigate(self):
        stale = [obs("o1", "torob", days_ago=60), obs("o2", "digikala", days_ago=61)]
        result = evaluate_opportunity(
            stale, [quote("o1", 1000), quote("o2", 1200)],
            review_decision=REVIEW, as_of=NOW, max_age_days=30,
        )
        self.assertEqual(result["status"], "stale_evidence")
        self.assertEqual(result["next_action"], "monitor")

    def test_single_source_does_not_receive_multi_source_score(self):
        same = [obs("o1", "torob", seller="a"), obs("o2", "torob", seller="b")]
        result = evaluate_opportunity(
            same, [quote("o1", 1000), quote("o2", 1200)],
            review_decision=REVIEW, as_of=NOW,
        )
        self.assertEqual(result["score_components"]["multi_source_coverage"], 0)
        self.assertEqual(result["next_action"], "investigate")

    def test_listing_and_seller_coverage_are_not_demand(self):
        result = evaluate_opportunity(self.items, self.quotes, review_decision=REVIEW, as_of=NOW)
        self.assertEqual(result["coverage"]["distinct_seller_count"], 2)
        self.assertEqual(result["demand_assessment"]["level"], "unknown")
        self.assertFalse(result["demand_assessment"]["verified_sales_available"])

    def test_price_dispersion_is_not_margin(self):
        result = evaluate_opportunity(self.items, self.quotes, review_decision=REVIEW, as_of=NOW)
        summary = result["price_summary"]
        self.assertEqual(summary["observed_asking_price_dispersion_pct"], "20.00")
        self.assertIn("not margin", summary["interpretation"])

    def test_empty_observations_reject_candidate(self):
        result = evaluate_opportunity([], [], review_decision=REVIEW, as_of=NOW)
        self.assertEqual(result["next_action"], "reject")
        self.assertEqual(result["readiness_score"], 0)

    def test_naive_as_of_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "timezone_aware"):
            evaluate_opportunity(self.items, self.quotes, review_decision=REVIEW, as_of=datetime(2026, 12, 8))

    def test_ranking_sorts_by_score_and_stable_candidate_id(self):
        candidates = [
            {"candidate_id": "b", "score_type": "evidence_readiness_not_profitability", "readiness_score": 80},
            {"candidate_id": "a", "score_type": "evidence_readiness_not_profitability", "readiness_score": 80},
            {"candidate_id": "c", "score_type": "evidence_readiness_not_profitability", "readiness_score": 95},
        ]
        ranked = rank_opportunities(candidates)
        self.assertEqual([x["candidate_id"] for x in ranked], ["c", "a", "b"])
        self.assertEqual([x["rank"] for x in ranked], [1, 2, 3])
        self.assertNotIn("rank", candidates[0])

    def test_ranking_rejects_duplicate_candidate_ids(self):
        item = {"candidate_id": "same", "score_type": "evidence_readiness_not_profitability", "readiness_score": 50}
        with self.assertRaisesRegex(ValueError, "duplicate_candidate_id"):
            rank_opportunities([item, item])

    def test_ranking_rejects_non_evidence_score(self):
        item = {"candidate_id": "x", "score_type": "profitability", "readiness_score": 99}
        with self.assertRaisesRegex(ValueError, "unsupported_candidate_score_type"):
            rank_opportunities([item])

    def test_duplicate_observation_id_with_conflicting_payload_is_rejected(self):
        changed = obs("o1", "torob", amount=9999)
        with self.assertRaisesRegex(ValueError, "observation_id_collision"):
            evaluate_opportunity(
                [self.items[0], changed], self.quotes,
                review_decision=REVIEW, as_of=NOW,
            )


if __name__ == "__main__":
    unittest.main()
