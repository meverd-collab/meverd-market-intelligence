from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from meverd_market_intelligence import (
    EvidenceType, MarketObservation, Price, Quality, RecordType, Source,
)
from meverd_market_intelligence.observation_store import SQLiteObservationStore

NOW = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)


def observation(oid="torob-1", *, amount=125000, source=Source.TOROB):
    return MarketObservation(
        observation_id=oid, source=source, source_record_id="listing-1",
        source_url="https://example.test/listing-1", observed_at=NOW,
        record_type=RecordType.PRODUCT_LISTING,
        evidence_type=EvidenceType.ASKING_PRICE,
        product={"title": "نمونه کالا", "brand": "Example"},
        seller={"name": "seller-1"},
        price=Price(amount, "IRT", "asking", f"{amount} تومان"),
        availability="available", quality=Quality("B", ("fixture",)),
        collection={"collected_at": NOW.isoformat()},
        raw={"source_payload": {"amount": amount}},
    )


class SQLiteObservationStoreTests(unittest.TestCase):
    def test_round_trip_survives_close_and_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.sqlite3"
            item = observation()
            with SQLiteObservationStore(path) as store:
                self.assertEqual(store.append_observations([item])["inserted"], 1)
                self.assertEqual(store.count(), 1)
            with SQLiteObservationStore(path) as reopened:
                loaded = reopened.load_observations()
                self.assertEqual(len(loaded), 1)
                self.assertEqual(loaded[0].to_dict(), item.to_dict())

    def test_exact_repeat_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteObservationStore(Path(directory) / "db.sqlite3") as store:
                self.assertEqual(store.append_observations([observation()])["inserted"], 1)
                result = store.append_observations([observation()])
                self.assertEqual(result["inserted"], 0)
                self.assertEqual(result["duplicates"], 1)
                self.assertEqual(store.count(), 1)

    def test_conflicting_existing_id_is_rejected_without_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteObservationStore(Path(directory) / "db.sqlite3") as store:
                store.append_observations([observation()])
                with self.assertRaisesRegex(ValueError, "observation_id_collision"):
                    store.append_observations([observation(amount=999)])
                self.assertEqual(store.count(), 1)
                self.assertEqual(store.load_observations()[0].price.amount, 125000)

    def test_conflict_inside_batch_is_rejected_before_write(self):
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteObservationStore(Path(directory) / "db.sqlite3") as store:
                with self.assertRaisesRegex(ValueError, "observation_id_collision"):
                    store.append_observations([
                        observation("new-1"), observation("new-1", amount=999),
                    ])
                self.assertEqual(store.count(), 0)

    def test_exact_duplicate_inside_batch_is_stored_once(self):
        with tempfile.TemporaryDirectory() as directory:
            item = observation()
            with SQLiteObservationStore(Path(directory) / "db.sqlite3") as store:
                result = store.append_observations([item, item])
                self.assertEqual(result["inserted"], 1)
                self.assertEqual(result["duplicates"], 1)
                self.assertEqual(store.count(), 1)

    def test_batch_is_atomic_when_later_item_conflicts(self):
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteObservationStore(Path(directory) / "db.sqlite3") as store:
                store.append_observations([observation("existing")])
                with self.assertRaisesRegex(ValueError, "observation_id_collision"):
                    store.append_observations([
                        observation("new"), observation("existing", amount=700),
                    ])
                self.assertEqual(store.count(), 1)
                self.assertEqual(
                    [item.observation_id for item in store.load_observations()],
                    ["existing"],
                )

    def test_source_filter_returns_only_requested_source(self):
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteObservationStore(Path(directory) / "db.sqlite3") as store:
                store.append_observations([
                    observation("torob-1", source=Source.TOROB),
                    observation("digikala-1", source=Source.DIGIKALA),
                ])
                self.assertEqual(
                    [item.source for item in store.load_observations(source="digikala")],
                    [Source.DIGIKALA],
                )

    def test_source_filter_rejects_unknown_source(self):
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteObservationStore(Path(directory) / "db.sqlite3") as store:
                with self.assertRaisesRegex(ValueError, "unsupported_source_filter"):
                    store.load_observations(source="unknown-market")

    def test_rejects_non_observation_input(self):
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteObservationStore(Path(directory) / "db.sqlite3") as store:
                with self.assertRaisesRegex(TypeError, "MarketObservation"):
                    store.append_observations([{"observation_id": "fake"}])

    def test_memory_database_is_supported_for_short_lived_tests(self):
        with SQLiteObservationStore(":memory:") as store:
            self.assertEqual(store.count(), 0)
            store.append_observations([observation()])
            self.assertEqual(store.count(), 1)


if __name__ == "__main__":
    unittest.main()
