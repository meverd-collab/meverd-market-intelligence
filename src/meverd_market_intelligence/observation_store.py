"""Durable, append-only SQLite storage for canonical market observations.

The store is local and offline. It never fetches marketplace data or changes
existing observations. SQLite is part of Python's standard library.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Iterable, Any

from .models import EvidenceType, MarketObservation, Price, Quality, RecordType, Source

SCHEMA_VERSION = "1"


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False, default=str)


def _observation_from_dict(payload: dict[str, Any]) -> MarketObservation:
    price_data = payload.get("price")
    price = None if price_data is None else Price(
        amount=price_data.get("amount"),
        currency=price_data["currency"],
        price_kind=price_data.get("price_kind", "asking"),
        original_text=price_data.get("original_text"),
    )
    quality_data = payload["quality"]
    return MarketObservation(
        observation_id=payload["observation_id"],
        source=Source(payload["source"]),
        source_record_id=payload.get("source_record_id"),
        source_url=payload.get("source_url"),
        observed_at=datetime.fromisoformat(payload["observed_at"]),
        record_type=RecordType(payload["record_type"]),
        evidence_type=EvidenceType(payload["evidence_type"]),
        product=payload.get("product"),
        seller=payload.get("seller"),
        price=price,
        availability=payload.get("availability"),
        quality=Quality(grade=quality_data["grade"],
                        issues=tuple(quality_data.get("issues", []))),
        collection=payload.get("collection"),
        raw=payload["raw"],
    )


class SQLiteObservationStore:
    """Append-only SQLite ledger with idempotent writes and collision checks.

    Use a filesystem path for durable storage. The special in-memory database
    is accepted for tests and does not survive closing the connection.
    """

    def __init__(self, database_path: str | Path, *, timeout_seconds: float = 10.0):
        raw_path = str(database_path)
        if not raw_path:
            raise ValueError("database_path_required")
        self.database_path = (
            raw_path if raw_path == ":memory:" else str(Path(raw_path).expanduser())
        )
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds_must_be_positive")
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(
            self.database_path, timeout=timeout_seconds, isolation_level=None,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute(f"PRAGMA busy_timeout = {int(timeout_seconds * 1000)}")
        if self.database_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
            self._connection.execute("PRAGMA synchronous = FULL")
        self._initialize()

    def _initialize(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS store_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS observations (
                observation_id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                source_record_id TEXT,
                source_url TEXT,
                observed_at TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                persisted_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_observations_source_time
                ON observations(source, observed_at, observation_id);
            CREATE INDEX IF NOT EXISTS idx_observations_source_record
                ON observations(source, source_record_id);
            """
        )
        row = self._connection.execute(
            "SELECT value FROM store_metadata WHERE key = 'schema_version'"
        ).fetchone()
        if row is None:
            self._connection.execute(
                "INSERT INTO store_metadata(key, value) VALUES('schema_version', ?)",
                (SCHEMA_VERSION,),
            )
        elif row["value"] != SCHEMA_VERSION:
            raise RuntimeError(f"unsupported_observation_store_schema:{row['value']}")

    def append_observations(self, observations: Iterable[MarketObservation]) -> dict[str, int]:
        """Atomically append new records; exact repeats are ignored.

        Reusing an observation ID with a different canonical payload aborts
        the complete batch and raises ValueError.
        """
        items = list(observations)
        prepared: list[tuple[MarketObservation, str, str]] = []
        batch_ids: dict[str, str] = {}
        batch_duplicates = 0
        for item in items:
            if not isinstance(item, MarketObservation):
                raise TypeError("store_accepts_MarketObservation_instances_only")
            payload_json = _canonical_json(item.to_dict())
            digest = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
            previous = batch_ids.get(item.observation_id)
            if previous is not None and previous != digest:
                raise ValueError("observation_id_collision_with_different_payload")
            if previous is None:
                prepared.append((item, payload_json, digest))
                batch_ids[item.observation_id] = digest
            else:
                batch_duplicates += 1

        inserted = 0
        duplicates = batch_duplicates
        self._connection.execute("BEGIN IMMEDIATE")
        try:
            for item, payload_json, digest in prepared:
                existing = self._connection.execute(
                    "SELECT payload_sha256 FROM observations WHERE observation_id = ?",
                    (item.observation_id,),
                ).fetchone()
                if existing is not None:
                    if existing["payload_sha256"] != digest:
                        raise ValueError("observation_id_collision_with_different_payload")
                    duplicates += 1
                    continue
                self._connection.execute(
                    """
                    INSERT INTO observations (
                        observation_id, source, source_record_id, source_url,
                        observed_at, payload_json, payload_sha256, persisted_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (item.observation_id, item.source.value, item.source_record_id,
                     item.source_url, item.observed_at.isoformat(), payload_json, digest,
                     datetime.now(timezone.utc).isoformat()),
                )
                inserted += 1
            self._connection.execute("COMMIT")
        except Exception:
            self._connection.execute("ROLLBACK")
            raise
        return {"inserted": inserted, "duplicates": duplicates, "total_input": len(items)}

    def load_observations(self, *, source: str | None = None) -> list[MarketObservation]:
        """Load validated canonical observations in deterministic order."""
        if source is not None and source not in {item.value for item in Source}:
            raise ValueError("unsupported_source_filter")
        if source is None:
            rows = self._connection.execute(
                "SELECT payload_json FROM observations ORDER BY observed_at, observation_id"
            ).fetchall()
        else:
            rows = self._connection.execute(
                "SELECT payload_json FROM observations WHERE source = ? "
                "ORDER BY observed_at, observation_id", (source,),
            ).fetchall()
        return [_observation_from_dict(json.loads(row["payload_json"])) for row in rows]

    def count(self) -> int:
        row = self._connection.execute(
            "SELECT COUNT(*) AS count FROM observations"
        ).fetchone()
        return int(row["count"])

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "SQLiteObservationStore":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
