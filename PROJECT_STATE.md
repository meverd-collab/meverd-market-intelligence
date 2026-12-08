# MEVERD Market Intelligence — Project State

## Mission
Build a lightweight, evidence-first market intelligence engine for Iranian marketplaces. It collects permitted public observations, normalizes them, links comparable products, tracks changes, and produces auditable opportunity signals for MEVERD.

## Current source scope
- **Torob** — bounded public search and seller-offer adapters implemented and live-probed.
- **Digikala** — bounded NestAPI search adapter implemented and live-probed.
- **Basalam** — bounded NestAPI search adapter implemented and live-probed.
- **Divar** — explicitly excluded from the current source scope and validation workflow.

## Collector phase status
**Completed with documented limitations** as of the approved manual validation run [47983081770](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/47983081770).

Verified in that run:
- All **42/42 offline unit tests passed**.
- Torob returned 5 search results; the tested UUID product keys produced canonical product URLs.
- Torob seller probe returned 9 offers across 8 shops for one selected product.
- Digikala returned 5 results.
- Basalam returned 25 results on its first page.
- No source request failures were reported.
- Query relevance diagnostics and cross-source matching executed. Two cross-source candidates were emitted for manual review (scores 0.675 and 0.6536); neither was automatically merged or price-compared.

This verifies the bounded adapters and the tested code paths. It does **not** establish complete marketplace coverage, stable provider availability, commercial-use permission, sales/demand, or verified price comparability.

## Known limitations and unresolved evidence
- Torob seller-offer price currency and sale unit remain unverified; raw values must not be treated as normalized quotes.
- Torob search-card price currency/unit are not independently confirmed.
- Some Basalam results do not include a source URL; retain source identifiers/raw evidence where available and do not invent URLs.
- Match candidates are pairwise suggestions, not verified SKU identity. Human review is required; no transitive clustering or auto-merge.
- The two observed match candidates were not price-comparable.
- Listing presence, seller count, and asking prices are not proof of completed sales or demand.
- Commercial reuse permission, provider SLA, long-term availability, and full coverage remain unverified.

## Non-negotiable data rules
- Never fabricate prices, sales, demand, market share, costs, or margins.
- Every observation must retain source identity, source URL or source record identifier when available, collection time, and evidence quality.
- Missing, stale, conflicting, or weak evidence must be explicitly flagged.
- Keep raw IRR/IRT values distinct. Derived comparison may convert only explicitly identified IRT to IRR at the documented 1:10 rate, while retaining raw amount and currency.
- Asking prices remain distinct from verified transaction prices.
- No bypassing authentication, CAPTCHAs, rate limits, or other access controls.

## Governance and execution policy
- Repository changes are prepared on feature branches.
- No merge without explicit user approval.
- No workflow, scheduled job, or other project run without explicit user approval.
- Before a run, disclose its purpose, expected resource consumption, external network activity, and possible side effects.
- Production collection and scheduled collection remain disabled.
- No purchase, payment, account action, seller contact, or external business commitment is authorized by this project.

## Implemented
- Canonical MarketObservation model, schemas, normalization, provenance, freshness, and quality checks.
- Read-only Torob search and bounded seller-offer adapters.
- Read-only NestAPI adapters for Digikala and Basalam.
- Conservative cross-source pair matching with specification/brand/color/variant conflict safeguards.
- Query relevance diagnostics (high/partial/low); results are retained rather than silently discarded.
- Torob UUID-only canonical product URL fallback; arbitrary/non-UUID keys never receive invented URLs.
- Currency-gated price-comparison logic; unknown-currency Torob prices are excluded.
- Offline fixture/unit tests for core logic, adapters, seller parsing, matching, and relevance.
- Manual validation workflow with offline tests and at most four bounded read-only requests.
- Divar excluded from source registry and workflow.

## Phase 2 — Market opportunity engine
The phase sequence is defined in [docs/PHASE_2.md](docs/PHASE_2.md):
1. Build a reviewable product-identity/SKU mapping layer; ambiguous candidates stay unresolved.
2. Normalize comparable prices only when currency, unit, package quantity, and product identity are sufficiently verified.
3. Define timestamped observation history with deduplication and source provenance; keep collection manual and bounded.
4. Generate explainable opportunity signals only from comparable evidence, with missing inputs and confidence exposed.
5. Produce a human-review report; no purchase or seller contact.

### 2.1 Product identity/SKU review — prepared on feature branch
- Branch: phase2/sku-identity-review-layer
- PR: [#20](https://github.com/meverd-collab/meverd-market-intelligence/pull/20)
- Adds deterministic identity extraction and pairwise review suggestions.
- Extracts only explicit product-family phrases, structured/explicit brand and model, recognized dimensions, explicit package quantity, and variant descriptors.
- Missing attributes remain unknown. Conflicts block strong candidates.
- Strong candidates still require human confirmation.
- No transitive clustering, auto-confirmation, source-record merge, live source request, or workflow execution.
- Thirteen focused SKU identity tests are included. The full offline suite passed **55/55 tests** in PR validation run [47989014985](https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/47989014985). No live marketplace requests were made by that test run.

### 2.2 Price comparability and normalization — implemented on feature branch
- Branch: phase2/price-normalization
- Adds price_normalization.py and the public normalize_comparable_price API.
- A comparable price requires explicit human-confirmed SKU identity, asking-price evidence, explicit IRR/IRT currency, available status, positive package quantity, and a recognized sellable unit.
- Explicit IRT converts to IRR at 1:10; original amount, currency, display text, source, and timestamp are retained in the result. The source observation is never modified.
- Package price is divided only by an explicit count of rolls, sheets, pieces, or devices. Generic count, unknown Torob seller currency, unknown availability, and missing SKU confirmation are blocked with reason codes.
- Dimensions remain SKU attributes; no price-per-meter/kg inference, no margin calculation, and no transaction-price mixing.
- Eighteen focused offline tests were included; the complete offline suite passed 73/73 in PR validation. No live marketplace request was made.
- PR#21 was merged to main (merge commit f0e3f7e981d50ba8fdd1aa8fa2bce3a951db7b7f).
- Documentation: docs/PRICE_NORMALIZATION.md and docs/PHASE_2.md.

### 2.3 Observation and price history — merged and offline-validated
- PR#22: https://github.com/meverd-collab/meverd-market-intelligence/pull/22
- Merge commit: 75f6043ce7b9ef3890780b2ee65829a6599f898a
- Adds deterministic, in-memory history construction from canonical MarketObservation records.
- Preserves every unique source observation and provenance; identical snapshots are retained while redundant change events are coalesced.
- Detects first_seen, price_changed, availability_changed, and metadata_changed; exposes first/last seen timestamps and current state.
- Separates observed_at from explicitly supplied collection time and source-reported update time.
- Uses source record ID, then source URL, as stable grouping keys; falls back to observation ID rather than guessing identity.
- Absence is classified as disappeared only when a caller explicitly attests to a complete scan with a matching non-empty scan-scope ID; otherwise status remains unknown.
- No database, persistent file store, scheduler, live request, or production collection is introduced.
- Eighteen focused history tests were added. The full offline suite passed 91/91 in PR validation run https://github.com/meverd-collab/meverd-market-intelligence/actions/runs/48003331944. No live marketplace requests were made.

### 2.4 Opportunity signals and evidence-readiness ranking — prepared on feature branch
- Branch: phase2/opportunity-signals-ranking
- Adds deterministic evaluate_opportunity() and a versioned evidence-readiness score, not a profitability score.
- Requires a reviewer reference and rationale for human-confirmed SKU identity before normalized quotes are used.
- Rejects quotes outside candidate evidence, wrong SKU, incompatible units/currencies, invalid quotes, and duplicate quotes for one observation.
- Exposes comparable asking-price dispersion only; no margin, arbitrage, ROI, or demand claim.
- Demand remains unknown; unit economics remain null; missing cost and demand inputs are surfaced.
- Focused offline tests are authored but not yet executed.

## Still disabled / not yet implemented
- Production collection and scheduled execution.
- Persistent product identity catalog and reviewed SKU-level mapping.
- Durable observation/price-history storage.
- Persistent product identity catalog and reviewed SKU-level mapping.
- Durable observation/price-history storage.
- Opportunity signal implementation is under review; MEVERD manager integrations are not yet implemented.
- Any automated commercial action.

## Next action
Review the Phase 2.4 opportunity-signal branch and its offline tests, then open a PR after explicit approval. Do not run GitHub Actions/live workflows or merge without separate explicit user approval.
