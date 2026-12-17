# MEVERD Market Intelligence

A lightweight, evidence-first market intelligence engine for Iranian marketplaces.

Current source scope: **Torob, Digikala, and Basalam**. Divar is excluded.

## Collector status
The bounded, read-only adapters have passed the approved manual validation run [47983081770](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/47983081770): 42/42 offline unit tests passed, and all three sources returned results. This is a technical validation of the tested paths, not proof of complete coverage, commercial-use permission, demand, or production readiness.

Known limitations:
- Torob seller price currency and unit remain unverified; raw values are not comparable quotes.
- Some Basalam records have no source URL.
- Cross-source matches are review candidates only; no automatic SKU merge.
- Production collection and scheduled execution remain disabled.

## Core package
- Canonical market-observation contract.
- Isolated read-only adapter for each marketplace.
- Persian/Arabic digit normalization and conservative title normalization.
- Provenance, freshness, and evidence-quality checks.
- JSON Schemas for observations and opportunity candidates.

## Marketplace adapters

### Torob
Uses the public product search endpoint `/v4/base-product/search/`. Search returns up to five cards per bounded request. Product key, title, source URL (or UUID-derived canonical URL when valid), image, and raw price are preserved.

Torob search-card and seller-offer price currency and sale unit are not independently confirmed. The adapter does not normalize these raw values into comparable price quotes. Seller-offer probing is bounded to one selected product page.

### Digikala and Basalam
Use NestAPI public JSON search endpoints:
- Digikala: `/apis-1/search-digikala`
- Basalam: `/apis-1/search-basalam`

Both adapters use Python's standard library, one GET request per source, bounded response size and timeout, and preserve raw source records. Basalam's provider may return 25 records on its first page even when the probe asks for a smaller display limit.

Technical reachability does not establish commercial-use permission, an SLA, complete coverage, or production readiness.

## Phase 2 — Market opportunity engine
Implemented phases cover reviewable product identity, strict price comparability, timestamped observation history, explainable opportunity signals, and a unified human-review report. See [docs/PHASE_2.md](docs/PHASE_2.md) and PROJECT_STATE.md.

## Durable local observation history
The optional SQLite ledger is implemented with Python's standard library. See [docs/DURABLE_OBSERVATION_STORAGE.md](docs/DURABLE_OBSERVATION_STORAGE.md) for its append-only/idempotent API, persistence limits, and example. GitHub-hosted Actions runners are ephemeral; use a stable local disk or separately approved persistent volume for real retention.

## One-product live trial
A manual-only, read-only trial runner is prepared for one product query across Torob, Digikala, and Basalam. It stores canonical observations in SQLite and exports a review report. It is not scheduled and requires an explicit YES confirmation before live requests. See [docs/PRODUCT_LIVE_TRIAL.md](docs/PRODUCT_LIVE_TRIAL.md). No live trial has been run yet.

## Multi-product market statistics (offline)

The statistical analyzer reads a saved report.json; it does not contact marketplaces. It can analyze multiple products in one file and creates a seven-sheet Persian Excel workbook plus a JSON summary:

- Market summary, bulk statistics, packaged statistics, price outliers, seller comparison, incomplete data, and standardized observations.
- Seller identities are scoped to their source platform. Name-only identities are flagged and are not counted as verified seller IDs.
- Bulk and packaged offers remain separate. IRR and IRT remain separate; no implicit currency conversion is performed.
- The latest observation per source seller and comparable product group is used as the independent seller price sample. All source rows remain in the standardized-data sheet.
- Tukey 1.5×IQR outliers are flagged only when a group has at least four independent samples. Statistics are shown both with and without flagged outliers; no outlier is silently deleted.
- Missing/ambiguous values are retained in the incomplete-data sheet with reasons.

Local usage (requires the optional Excel dependency):

    python -m pip install -e ".[reports]"
    python scripts/analyze_market_report.py --input trial-output/report.json --output trial-output/market-statistics.xlsx

The existing manual product-trial workflow also exports this statistical workbook after a confirmed live trial. This is a reporting step only; it does not enable scheduled or automatic collection. Run the analyzer on an existing JSON file locally to avoid any marketplace requests.

## Local setup
Requires Python 3.11 or newer.

    python -m venv .venv
    python -m pip install -e .
    python -m unittest discover -s tests -v

## Data integrity rules
- A listing or seller count is not proof of a completed sale or real demand.
- Asking prices are not verified transaction prices.
- Keep IRR and IRT distinct; never silently convert Rial and Toman.
- Preserve source references, timestamps, and raw observed values.
- Unknown values remain unknown; they are never replaced by fabricated estimates.
- Do not bypass authentication, CAPTCHAs, rate limits, or other access controls.

## Governance
All collection is read-only. Production collection and scheduled execution remain disabled. Every workflow run and merge requires explicit user approval.

Cross-source match suggestions are available through the conservative pair matcher; records are never auto-merged and price comparison requires matching verified currency. See PROJECT_STATE.md, docs/ARCHITECTURE.md, docs/MARKETPLACE_ADAPTERS.md, docs/CROSS_SOURCE_MATCHING.md, docs/DATA_QUALITY.md, and docs/PHASE_2.md.
