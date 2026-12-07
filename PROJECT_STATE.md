# MEVERD Market Intelligence — Project State

## Mission
Build a lightweight, evidence-first market intelligence engine for Iranian marketplaces. It collects permitted public observations, normalizes them, links comparable products, tracks changes, and produces auditable opportunity signals for MEVERD.

## Current source scope
- Torob — bounded native public search adapter implemented; seller-offer collection remains separate.
- Digikala — NestAPI search adapter implemented; previous approved probe returned HTTP 200 and product JSON.
- Basalam — NestAPI search adapter implemented; previous approved probe returned HTTP 200 and product JSON.
- Divar — excluded from the current source scope and validation workflow.

## Non-negotiable data rules
- A listing, search result, or seller count is not proof of a completed sale or real demand.
- An advertised price is not a transaction price.
- Never fabricate prices, sales, demand, market share, costs, or margins.
- Every observation must retain source identity, source URL or source record identifier when available, collection time, and evidence quality.
- Missing, stale, conflicting, or weak evidence must be explicitly flagged.
- Torob search-card price currency and unit remain unknown until independently verified.
- No bypassing authentication, CAPTCHAs, rate limits, or other access controls.

## Governance and execution policy
- Repository changes are prepared on feature branches.
- No merge without explicit user approval.
- No workflow, scheduled job, or other project run without explicit user approval.
- Before a run, disclose its purpose, expected resource consumption, external network activity, and possible side effects.
- No purchase, payment, account action, or external business commitment is authorized by this project.

## Implemented in this change
- Read-only Torob search adapter: one GET request, maximum five search cards, 20-second timeout, 1 MB response cap.
- Torob search-card price retained as raw source data; no unverified currency conversion or normalized price quote.
- Read-only NestAPI adapters for Digikala and Basalam.
- Canonical mapping into MarketObservation.
- Offline fixture tests for all adapters.
- Validation workflow runs offline tests, then one bounded request per source (three requests total).
- Divar removed from current source registry and workflow.

## Still disabled / not yet validated
- Production collection and scheduling.
- Torob seller-offer integration into this package.
- Persistent storage and price history.
- Cross-source product identity matching and deduplication.
- Opportunity scoring and MEVERD manager integrations.
- Commercial reuse permissions and long-term provider availability.

## Next steps
1. Review the Torob adapter and offline tests.
2. Run the bounded three-source workflow only after explicit approval.
3. Inspect real Torob results and cross-check a sample against visible Torob product pages.
4. Verify Torob price currency/unit before any price comparison.
5. Then design seller-offer collection, matching, deduplication, and persistence.
