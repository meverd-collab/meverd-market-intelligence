# MEVERD Market Intelligence — Project State

## Mission
Build a lightweight, evidence-first market intelligence engine for Iranian marketplaces. It collects permitted public observations, normalizes them, links comparable products, tracks changes, and produces auditable opportunity signals.

## Current source scope
- **Torob** — bounded public search and seller-offer adapters implemented and live-probed.
- **Digikala** — bounded NestAPI search adapter implemented and live-probed, with access limitations documented.
- **Basalam** — bounded NestAPI search adapter implemented and live-probed.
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

## Phase 2.7 — one-product live trial (prepared; not run)
- Branch `phase2/product-live-trial` adds `scripts/run_product_trial.py` to query Torob, Digikala, and Basalam through existing read-only adapters, persist canonical observations in SQLite, and generate JSON + Markdown reports.
- Trial is capped at 5 stored search observations per source, one Torob seller-offer request (maximum 20 offers), 20-second request timeouts, and 1 MB maximum response per request.
- Adds isolated mocked orchestration tests under `scripts/tests/` and a manual-only Actions workflow guarded by `confirm_live_probe=YES`.
- The workflow retains SQLite + JSON + Markdown outputs as a seven-day artifact; Actions runner disk itself is ephemeral.
- Default proposed sample query: `ظرف غذای آلومینیومی یکبار مصرف`. No live query has been sent and no workflow has been run for this phase.

## Phase 2.8 — multi-product statistical reporting (implemented in feature branch)
- Adds an offline statistics engine that consumes the saved report.json and analyzes multiple product groups in one run.
- Uses the existing evidence-gated normalized prices; no price is inferred when currency, quantity, unit, sale format, or price basis is unknown.
- Seller identity is source-scoped. Stable source seller IDs are counted as verified; name-only identities are flagged separately.
- Bulk and packaged offers are separate groups; IRR and IRT are never silently combined.
- Price samples are deduplicated to the latest observation per source seller and comparable product group to avoid over-weighting repeat observations.
- Reports min/max, mean, median, Q1/Q3, IQR, sample standard deviation, MAD, sample counts, and Tukey outliers (minimum four independent samples).
- Produces statistics both with and without flagged outliers, plus incomplete-data and standardized-observation sheets. Outliers remain visible and are never silently deleted.
- Adds a seven-sheet Persian Excel report and JSON summary; extends the existing manual product-trial workflow to export it when the live-trial confirmation input is YES.
- This implementation does not execute a workflow, send marketplace requests, schedule collection, merge seller identities across sources, or perform commercial actions.

## Non-negotiable data and governance rules
- Never fabricate prices, sales, demand, market share, costs, or margins.
- Asking prices remain distinct from verified transaction prices.
- Unknown currency, units, availability, package quantity, or identity must be flagged, not guessed.
- No bypassing authentication, CAPTCHAs, rate limits, or other access controls.
- No merge without explicit user approval.
- No workflow, scheduled job, live collection, or other project run without explicit user approval.
- Before a run, disclose purpose, expected resource use, external network activity, and side effects.
- No purchase, payment, seller contact, shipment, or external business commitment is authorized.

## Still not implemented
- Persistent product/SKU review catalog.
- Long-term remote/shared database, backups, and automated ingestion.
- Manager-agent integration and CEO report handoff.
- Production/scheduled collection and monitoring.
- Verified demand, acquisition cost, logistics, tax, platform fees, and unit economics.

## Next action
Validate Phase 2.8 with offline tests and an existing saved report.json. Keep live collection and scheduled execution disabled unless separately approved.
