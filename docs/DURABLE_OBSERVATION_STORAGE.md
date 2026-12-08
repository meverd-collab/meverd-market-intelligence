# Durable Observation Storage

## Purpose
SQLiteObservationStore provides a small, durable local ledger for canonical MarketObservation records. It uses Python's standard-library sqlite3; no external database service, paid account, network access, or new package dependency is required.

## Quick start
    from meverd_market_intelligence import SQLiteObservationStore, build_observation_history

    # Use a stable local disk path outside temporary CI/workspace storage.
    with SQLiteObservationStore("/var/lib/meverd/market/observations.sqlite3") as store:
        result = store.append_observations(observations)
        print(result)  # inserted / duplicates / total_input

        all_observations = store.load_observations()
        torob_observations = store.load_observations(source="torob")
        history = build_observation_history(all_observations)

The observations variable must contain validated MarketObservation objects collected by an already-approved caller. The store does not collect marketplace data itself.

## Data guarantees
- Append-only observation ledger: existing records are never overwritten.
- observation_id is the primary key.
- Repeating the exact same observation is idempotent and is counted as a duplicate.
- Reusing an ID with a different canonical payload raises ValueError and rolls back the complete batch.
- Batch inserts are transactional (BEGIN IMMEDIATE / COMMIT / ROLLBACK).
- Canonical JSON and SHA-256 payload digests support deterministic collision checks.
- Source, source record ID, URL, observed timestamp, complete canonical payload, and persistence timestamp are retained.
- WAL mode and synchronous=FULL are enabled for filesystem databases.
- A schema version is recorded; unknown versions fail closed rather than silently migrating.

## Persistence boundary
A filesystem database survives process restarts only while its containing disk remains persistent and available. Use a stable local disk or a separately approved persistent volume. GitHub-hosted Actions runners are ephemeral: a SQLite file created in a workflow run is lost when that runner is discarded. This implementation deliberately does not upload database files to artifacts, commit data to Git, or connect to a remote database.

The special :memory: database is supported for tests only and is not durable. Keep real database files out of Git and protect the disk with normal operating-system access controls and backups.

## Read and history
load_observations() reconstructs validated canonical MarketObservation objects in deterministic timestamp/ID order. Its result can be passed directly to the existing build_observation_history() and build_opportunity_review_report() APIs.

## Deliberate non-goals
- No marketplace requests, scraping, or scheduler.
- No changes to source records or inferred product identity.
- No automatic SKU confirmation, cross-source merge, or commercial action.
- No cloud hosting, cross-machine synchronization, backup service, encryption key management, or retention policy.
- No claim that local SQLite is a shared multi-agent database. A future shared deployment requires a separately reviewed storage/backup/access design.
