"""Read-only quality and coverage audit for a MEVERD SQLite observation ledger."""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any


FIELDS = (
    "source_record_id",
    "source_url",
    "product.title",
    "seller.name",
    "price.amount",
    "price.currency",
    "availability",
)


def _get(payload: dict[str, Any], dotted: str) -> Any:
    value: Any = payload
    for part in dotted.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def audit_database(database: str | Path) -> dict[str, Any]:
    path = Path(database)
    if not path.is_file():
        raise FileNotFoundError(f"database_not_found:{path}")

    connection = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(observations)")
        }
        required = {"observation_id", "source", "observed_at", "payload_json"}
        if not required.issubset(columns):
            raise ValueError("unsupported_observation_database_schema")

        rows = connection.execute(
            "SELECT observation_id, source, observed_at, payload_json "
            "FROM observations ORDER BY observed_at, observation_id"
        ).fetchall()

        source_counts: Counter[str] = Counter()
        day_counts: Counter[str] = Counter()
        source_day_counts: Counter[tuple[str, str]] = Counter()
        missing: Counter[tuple[str, str]] = Counter()
        seller_keys: dict[str, set[str]] = defaultdict(set)
        invalid_json = 0
        invalid_timestamps = 0
        oldest = newest = None

        for row in rows:
            source = str(row["source"] or "unknown")
            source_counts[source] += 1
            timestamp = str(row["observed_at"] or "")
            try:
                parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                day = parsed.date().isoformat()
                oldest = timestamp if oldest is None or timestamp < oldest else oldest
                newest = timestamp if newest is None or timestamp > newest else newest
            except (TypeError, ValueError):
                invalid_timestamps += 1
                day = "invalid_timestamp"

            day_counts[day] += 1
            source_day_counts[(source, day)] += 1
            try:
                payload = json.loads(row["payload_json"])
                if not isinstance(payload, dict):
                    raise ValueError("payload_not_object")
            except (TypeError, json.JSONDecodeError, ValueError):
                invalid_json += 1
                payload = {}

            for field in FIELDS:
                value = _get(payload, field)
                if value is None or (isinstance(value, str) and not value.strip()):
                    missing[(source, field)] += 1

            seller = _get(payload, "seller")
            if isinstance(seller, dict):
                seller_id = seller.get("id")
                seller_name = seller.get("name")
                identity = seller_id if seller_id not in (None, "") else seller_name
                if identity not in (None, ""):
                    seller_keys[source].add(str(identity))

        total = len(rows)
        completeness = {}
        for source, count in sorted(source_counts.items()):
            completeness[source] = {
                field: {
                    "missing": missing[(source, field)],
                    "present": count - missing[(source, field)],
                    "missing_rate": round(missing[(source, field)] / count, 4) if count else None,
                }
                for field in FIELDS
            }

        return {
            "audit_schema_version": "1",
            "database": str(path),
            "audited_at": datetime.now(timezone.utc).isoformat(),
            "total_observations": total,
            "source_counts": dict(sorted(source_counts.items())),
            "unique_seller_identities_by_source": {
                source: len(values) for source, values in sorted(seller_keys.items())
            },
            "day_counts": dict(sorted(day_counts.items())),
            "source_day_counts": [
                {"source": source, "day": day, "observations": count}
                for (source, day), count in sorted(source_day_counts.items())
            ],
            "field_completeness": completeness,
            "oldest_observed_at": oldest,
            "newest_observed_at": newest,
            "invalid_payload_json_rows": invalid_json,
            "invalid_timestamp_rows": invalid_timestamps,
            "limitations": [
                "Observation counts are not sales or demand.",
                "Unique seller identities are source-local and depend on supplied seller IDs/names.",
                "Missingness is measured on canonical fields; raw source payloads may contain additional fields.",
                "This audit is read-only and does not repair or modify the database.",
            ],
        }
    finally:
        connection.close()


def write_outputs(report: dict[str, Any], output_dir: str | Path) -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "database-audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (out / "database-source-day.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("source", "day", "observations"))
        writer.writeheader()
        writer.writerows(report["source_day_counts"])


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit a MEVERD SQLite observation database (read-only).")
    parser.add_argument("--database", required=True, help="Path to observations.sqlite3")
    parser.add_argument("--output-dir", default="database-audit")
    args = parser.parse_args()
    report = audit_database(args.database)
    write_outputs(report, args.output_dir)
    print(json.dumps({
        "total_observations": report["total_observations"],
        "source_counts": report["source_counts"],
        "unique_seller_identities_by_source": report["unique_seller_identities_by_source"],
        "output_dir": str(args.output_dir),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
