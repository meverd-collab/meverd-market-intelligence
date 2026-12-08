from datetime import datetime, timezone
import unittest

from meverd_market_intelligence import (
    EvidenceType, MarketObservation, Price, Quality, RecordType, Source,
)
from meverd_market_intelligence.observation_history import (
    build_observation_history, classify_presence,
)

T0 = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)


def observation(
    observation_id,
    *,
    minute=0,
    source_record_id="listing-1",
    source_url="https://example.test/p/1",
    amount=100,
    currency="IRT",
    availability="available",
    title="نمونه محصول",
    collection=None,
):
    return MarketObservation(
        observation_id=observation_id,
        source=Source.TOROB,
        observed_at=T0.replace(minute=minute),
        record_type=RecordType.PRODUCT_LISTING,
        evidence_type=EvidenceType.ASKING_PRICE,
        quality=Quality(),
        raw={"original": observation_id, "amount": amount},
        source_record_id=source_record_id,
        source_url=source_url,
        product={"title": title},
        price=Price(amount, currency, "asking", f"{amount} تومان"),
        availability=availability,
        collection=collection,
    )


class ObservationHistoryTests(unittest.TestCase):
    def test_first_observation_creates_first_seen_event(self):
        history = build_observation_history([observation("o1")])
        record = next(iter(history.values()))
        self.assertEqual([e["event_type"] for e in record["events"]], ["first_seen"])
        self.assertEqual(record["observation_count"], 1)

    def test_price_change_is_detected_and_prior_observation_retained(self):
        history = build_observation_history([
            observation("o1", minute=0, amount=100),
            observation("o2", minute=5, amount=125),
        ])
        record = next(iter(history.values()))
        self.assertIn("price_changed", [e["event_type"] for e in record["events"]])
        self.assertEqual(record["observation_count"], 2)
        self.assertEqual(record["observations"][0]["price"]["amount"], 100)
        self.assertEqual(record["observations"][1]["price"]["amount"], 125)

    def test_availability_change_is_detected(self):
        history = build_observation_history([
            observation("o1", minute=0, availability="available"),
            observation("o2", minute=5, availability="unavailable"),
        ])
        events = next(iter(history.values()))["events"]
        self.assertIn("availability_changed", [e["event_type"] for e in events])

    def test_price_and_availability_changes_are_separate_events(self):
        history = build_observation_history([
            observation("o1", minute=0),
            observation("o2", minute=5, amount=140, availability="unavailable"),
        ])
        events = next(iter(history.values()))["events"]
        self.assertEqual(
            [e["event_type"] for e in events],
            ["first_seen", "price_changed", "availability_changed"],
        )

    def test_identical_snapshots_keep_both_observations_but_deduplicate_events(self):
        history = build_observation_history([
            observation("o1", minute=0),
            observation("o2", minute=5),
        ])
        record = next(iter(history.values()))
        self.assertEqual(record["observation_count"], 2)
        self.assertEqual(record["unchanged_snapshot_count"], 1)
        self.assertEqual(len(record["events"]), 1)
        self.assertEqual(record["last_seen_at"], observation("o2", minute=5).observed_at.isoformat())

    def test_grouping_uses_source_and_stable_source_record_id(self):
        history = build_observation_history([
            observation("o1", source_record_id="same-id", source_url="https://a.test"),
            observation("o2", minute=1, source_record_id="same-id", source_url="https://b.test"),
        ])
        self.assertEqual(len(history), 1)

    def test_url_is_fallback_identity_when_source_record_id_missing(self):
        history = build_observation_history([
            observation("o1", source_record_id=None, source_url="https://a.test"),
            observation("o2", minute=1, source_record_id=None, source_url="https://a.test"),
        ])
        self.assertEqual(len(history), 1)

    def test_observation_id_is_fallback_when_no_stable_reference_exists(self):
        history = build_observation_history([
            observation("o1", source_record_id=None, source_url=None),
            observation("o2", minute=1, source_record_id=None, source_url=None),
        ])
        self.assertEqual(len(history), 2)

    def test_conflicting_duplicate_observation_id_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "observation_id_collision"):
            build_observation_history([
                observation("o1", amount=100),
                observation("o1", amount=200),
            ])

    def test_exact_duplicate_observation_id_is_deduplicated(self):
        item = observation("o1")
        history = build_observation_history([item, item])
        self.assertEqual(next(iter(history.values()))["observation_count"], 1)

    def test_input_order_does_not_change_timeline(self):
        items = [observation("o2", minute=5, amount=125), observation("o1", minute=0)]
        forward = build_observation_history(items)
        reverse = build_observation_history(list(reversed(items)))
        self.assertEqual(
            next(iter(forward.values()))["events"],
            next(iter(reverse.values()))["events"],
        )

    def test_collection_and_source_update_times_are_separate(self):
        item = observation(
            "o1",
            collection={
                "collected_at": "2026-12-08T11:00:00+03:30",
                "source_updated_at": "2026-12-07T10:00:00+03:30",
            },
        )
        event = next(iter(build_observation_history([item]).values()))["events"][0]
        self.assertEqual(event["collection_time"], "2026-12-08T11:00:00+03:30")
        self.assertEqual(event["source_updated_at"], "2026-12-07T10:00:00+03:30")
        self.assertEqual(event["observed_at"], item.observed_at.isoformat())

    def test_invalid_or_naive_collection_timestamp_is_not_used(self):
        item = observation("o1", collection={"collected_at": "2026-12-08T11:00:00"})
        event = next(iter(build_observation_history([item]).values()))["events"][0]
        self.assertIsNone(event["collection_time"])

    def test_presence_is_unknown_for_incomplete_scan(self):
        result = classify_presence("torob|record:1", seen_source_keys=[], scan_complete=False)
        self.assertEqual(result["presence_status"], "unknown")

    def test_presence_is_present_when_seen(self):
        result = classify_presence(
            "torob|record:1", seen_source_keys=["torob|record:1"],
            scan_complete=True, scan_scope_id="scope-a", expected_scan_scope_id="scope-a",
        )
        self.assertEqual(result["presence_status"], "present")

    def test_absence_is_disappeared_only_for_complete_matching_scope(self):
        result = classify_presence(
            "torob|record:1", seen_source_keys=[], scan_complete=True,
            scan_scope_id="scope-a", expected_scan_scope_id="scope-a",
        )
        self.assertEqual(result["presence_status"], "disappeared")

    def test_absence_with_mismatched_scope_remains_unknown(self):
        result = classify_presence(
            "torob|record:1", seen_source_keys=[], scan_complete=True,
            scan_scope_id="scope-a", expected_scan_scope_id="scope-b",
        )
        self.assertEqual(result["presence_status"], "unknown")

    def test_absence_without_scope_id_remains_unknown(self):
        result = classify_presence(
            "torob|record:1", seen_source_keys=[], scan_complete=True,
            scan_scope_id=None, expected_scan_scope_id=None,
        )
        self.assertEqual(result["presence_status"], "unknown")


if __name__ == "__main__":
    unittest.main()
