# MEVERD Market Intelligence — Project State

## Mission
Build a lightweight, evidence-first market intelligence engine for Iranian marketplaces. It collects permitted public observations, normalizes them, links comparable products, tracks changes, and produces auditable opportunity signals.

## Current source scope
- **Torob** — read-only paginated search adapter (50 cards/page) and per-product seller-offer collection implemented; live completeness of multi-page collection is not yet verified.
- **Digikala** — read-only NestAPI pagination implemented using documented page/limit parameters (20/page); live multi-page completeness is not yet verified.
- **Basalam** — read-only NestAPI page traversal implemented; live multi-page completeness is not yet verified.
- **Divar** — explicitly excluded.

## Collector validation
The approved manual validation run [47983081770](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/47983081770) verified 42/42 offline tests, Torob product URLs and seller offers, Digikala and Basalam results, and no source request failures. This does not establish full marketplace coverage, stable availability, commercial reuse permission, sales/demand, or verified price comparability.

## Phase 2 status — implementation merged through 2.5
- **2.1 SKU identity:** deterministic extraction and pairwise review suggestions; conflicts and missing attributes remain explicit; no auto-confirmation or record merge. PR #20 merged; 55/55 tests passed in run [47989014985](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/47989014985).
- **2.2 Price normalization:** only explicit, human-confirmed SKU, IRR/IRT, availability, package quantity, and sale unit are normalized; raw values retained. PR #21 merged; 73/73 offline tests passed.
- **2.3 Observation history:** deterministic in-memory history, source provenance, timestamp separation, and conservative disappearance rules. PR #22 merged; 91/91 tests passed in run [48003331944](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/48003331944).
- **2.4 Opportunity signals and ranking:** explainable evidence-readiness score (not profitability), reviewer gate, quote blockers, unknown demand, null unit economics, deterministic ranking. PR #23 merged to main as commit `0d17b7ae0262857ba4ae04d57d7b831e84515d92`; offline run [48004361573](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/48004361573) passed 107/107 tests.

## Phase 2.5 — unified human-review pipeline (merged)
- PR #24 merged to main as commit `39fef5bfe7f284087e451aa8a17425d1b72c4393`.
- `build_opportunity_review_report()` integrates identity extraction, pairwise suggestions, normalization, observation history, opportunity evaluation, and deterministic ranking.
- Offline validation passed 118/118 tests in [run 48004968469](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/48004968469).
- No live marketplace requests or commercial actions were performed.

## Phase 2.6 — durable observation storage (merged)
- PR #25 merged to main as commit `4e681b4998a0d6b94ef580fcfe0570e97b6a393d`; offline validation passed 128/128 tests in [run 48006893740](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/48006893740).
- Adds standard-library SQLiteObservationStore as an append-only local observation ledger.
- Uses canonical JSON + SHA-256, unique observation IDs, idempotent exact duplicates, conflict rejection, and atomic batch writes.
- Reopens and reconstructs validated MarketObservation objects in deterministic order; can feed existing history and opportunity report APIs.
- Local database files are ignored by Git. GitHub-hosted Actions storage is ephemeral and is not treated as durable storage.
- No remote database, automated ingestion, scheduler, live collection, or commercial action is enabled.

## Phase 2.7 — paginated one-product live trial (implemented; not run after pagination changes)
- Branch `feature/market-database-audit` updates `scripts/run_product_trial.py` to query all accessible pages from Torob, Digikala, and Basalam through read-only adapters, persist canonical observations in SQLite, and generate JSON + Markdown reports.
- Torob requests up to 50 search cards per page and requests seller offers for every distinct returned product key; all offer rows in each response are preserved.
- Digikala uses 20 results per page; Basalam uses its documented page parameter. Earlier pages remain in the report if a later page fails.
- Repeated-page detection prevents endless loops. An emergency safety ceiling of 1,000 pages per source is reported explicitly if reached.
- Request timeout remains 20 seconds and maximum response size remains 1 MB per request.
- Offline orchestration/adapter tests were updated but have not been run. No Actions workflow or live marketplace request was executed for these changes.
- The manual-only Actions workflow remains guarded by `confirm_live_probe=YES`; Actions runner storage and its seven-day artifact are not permanent multi-day storage.
- The source pages and seller responses still require an explicitly approved live probe to confirm actual completeness and provider behavior.

## Non-negotiable data and governance rules
- Never fabricate prices, sales, demand, market share, costs, or margins.
- Asking prices remain distinct from verified transaction prices.
- Unknown currency, units, availability, package quantity, or identity must be flagged, not guessed.
- No bypassing authentication, CAPTCHAs, rate limits, or other access controls.
- No merge without explicit user approval.
- No workflow, scheduled job, live collection, or other project run without explicit user approval.
- Before a run, disclose purpose, expected resource use, external network activity, and side effects.
- No purchase, payment, seller contact, shipment, or external business commitment is authorized.

## Phase 2.8 — read-only market database audit (prepared on this branch)
- Adds `scripts/audit_market_database.py`, offline tests, and `docs/MARKET_DATABASE_AUDIT.md`.
- The audit reads an existing SQLite ledger without changing it and exports JSON/CSV coverage, source/day counts, seller identity counts, missingness, timestamp bounds, and invalid-record counts.
- PR #40 is open as Draft; not merged. No tests or Actions were run for this audit.

## Still not implemented
- Persistent product/SKU review catalog.
- Long-term remote/shared database, backups, and automated ingestion. The CLI can use a stable SQLite path, but the GitHub-hosted runner remains ephemeral; no shared storage provider has been selected.
- Manager-agent integration and CEO report handoff.
- Production/scheduled collection and monitoring.
- Verified demand, acquisition cost, logistics, tax, platform fees, and unit economics.

## Next action
Review the updated pagination and audit changes in PR #40. Do not run Actions or live marketplace probes until the user explicitly approves the expected request volume and GitHub Actions cost. Keep scheduled collection disabled.
