# Market database audit

The read-only audit utility inspects an existing MEVERD SQLite observation ledger without changing it.

## Run

```bash
python scripts/audit_market_database.py --database trial-output/observations.sqlite3 --output-dir database-audit
```

It produces:
- `database-audit.json`: total observations, counts by source and day, source-local distinct seller identities, canonical-field missingness, oldest/newest observation timestamps, and invalid-row counts.
- `database-source-day.csv`: daily observation counts per source, suitable for spreadsheet review.

## What it does not claim

- Listing/observation counts are not sales, demand, or market share.
- Seller identity counts are source-local; the same seller may appear differently across sources.
- Missing canonical fields do not mean the raw source payload lacks the information.
- The utility does not fix, enrich, delete, or deduplicate records. It opens SQLite in read-only mode.

## Important database retention limitation

The current manual GitHub workflow creates a fresh runner filesystem for each run and uploads the SQLite file as a seven-day artifact. That is a downloadable run snapshot, not a continuously shared multi-day database. The SQLite store itself supports durable append-only history when given the same file path on a persistent disk. A persistent host/volume and backup strategy are still required for unattended multi-day collection.
