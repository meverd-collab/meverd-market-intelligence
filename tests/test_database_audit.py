import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from scripts.audit_market_database import audit_database, write_outputs


class DatabaseAuditTests(unittest.TestCase):
    def test_audit_reports_sources_days_missingness_and_sellers(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "observations.sqlite3"
            connection = sqlite3.connect(db)
            connection.execute(
                "CREATE TABLE observations (observation_id TEXT PRIMARY KEY, "
                "source TEXT, observed_at TEXT, payload_json TEXT)"
            )
            payload = {
                "source_record_id": "p1",
                "source_url": "https://example.test/p1",
                "product": {"title": "لواشک"},
                "seller": {"id": 12, "name": "فروشنده"},
                "price": {"amount": 1000, "currency": "IRT"},
                "availability": "available",
            }
            connection.execute(
                "INSERT INTO observations VALUES (?, ?, ?, ?)",
                ("o1", "torob", "2026-12-09T08:00:00+00:00",
                 json.dumps(payload, ensure_ascii=False)),
            )
            connection.execute(
                "INSERT INTO observations VALUES (?, ?, ?, ?)",
                ("o2", "torob", "2026-12-09T09:00:00+00:00",
                 json.dumps({"product": {"title": "لواشک"}}, ensure_ascii=False)),
            )
            connection.commit()
            connection.close()

            report = audit_database(db)
            self.assertEqual(report["total_observations"], 2)
            self.assertEqual(report["source_counts"], {"torob": 2})
            self.assertEqual(report["unique_seller_identities_by_source"], {"torob": 1})
            self.assertEqual(report["day_counts"], {"2026-12-09": 2})
            self.assertEqual(report["field_completeness"]["torob"]["source_url"]["missing"], 1)

            out = Path(tmp) / "out"
            write_outputs(report, out)
            self.assertTrue((out / "database-audit.json").is_file())
            self.assertTrue((out / "database-source-day.csv").is_file())

    def test_missing_database_fails_clearly(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                audit_database(Path(tmp) / "missing.sqlite3")


if __name__ == "__main__":
    unittest.main()
