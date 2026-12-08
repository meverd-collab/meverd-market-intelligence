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

## Phase 2.5 — unified human-review pipeline
- Implementation prepared on branch `phase2/opportunity-review-pipeline`.
- Adds `build_opportunity_review_report()` to connect identity extraction, pairwise suggestions, price normalization, observation history, opportunity evaluation, and deterministic ranking.
- Requires explicit reviewed groups with confirmed SKU ID, reviewer reference, and rationale before combining observations or normalizing their prices.
- Unreviewed observations remain separate; overlapping groups and conflicting identifiers are rejected.
- Pairwise work is bounded and any truncation is reported.
- Output is JSON-compatible and includes evidence, quote blockers, histories, ranked candidates, and governance flags.
- No network access, persistent storage, scheduler, auto-merge, or external commercial action.
- Validation workflow has **not** been run for this branch. No Actions run was triggered.

## Phase 2.5 — unified human-review pipeline (merged)
- PR #24 merged to main as commit `39fef5bfe7f284087e451aa8a17425d1b72c4393`.
- `build_opportunity_review_report()` integrates identity extraction, pairwise suggestions, normalization, observation history, opportunity evaluation, and deterministic ranking.
- Offline validation passed 118/118 tests in [run 48004968469](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/48004968469).
- No live marketplace requests or commercial actions were performed.

## Phase 2.6 — durable observation storage (implementation under review)
- Adds standard-library SQLiteObservationStore as an append-only local observation ledger.
- Uses canonical JSON + SHA-256, unique observation IDs, idempotent exact duplicates, conflict rejection, and atomic batch writes.
- Reopens and reconstructs validated MarketObservation objects in deterministic order; can feed existing history and opportunity report APIs.
- Local database files are ignored by Git. GitHub-hosted Actions storage is ephemeral and is not treated as durable storage.
- No remote database, automated ingestion, scheduler, live collection, or commercial action is enabled.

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
- Remote/shared durable storage and automated ingestion (local SQLite implementation is under review).
- Manager-agent integration and CEO report handoff.
- Production/scheduled collection and monitoring.
- Verified demand, acquisition cost, logistics, tax, platform fees, and unit economics.

## Next action
Validate and review the Phase 2.6 SQLite storage implementation; keep collection and scheduling disabled.
