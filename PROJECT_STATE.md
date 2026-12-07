# MEVERD Market Intelligence — Project State

## Mission
Build a lightweight, evidence-first market intelligence engine for Iranian marketplaces. It collects permitted public observations, normalizes them, links comparable products, tracks changes, and produces auditable opportunity signals for MEVERD.

## Current source scope
- Torob — bounded native public search and seller-offer adapters implemented; seller endpoint validation remains pending.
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
- Read-only Torob seller-offer adapter: one seller-page GET per product key, maximum 50 parsed offers, 20-second timeout, 1 MB response cap; seller price currency/unit remain unknown.
- Torob search-card price retained as raw source data; no unverified currency conversion or normalized price quote.
- Read-only NestAPI adapters for Digikala and Basalam.
- Canonical mapping into MarketObservation.
- Conservative cross-source pair matcher for Torob, Digikala, and Basalam; numeric specification, explicit color, brand, and variant conflicts block a candidate.
- Price-comparison gate requires high-confidence identity plus matching explicitly known currency; Torob unknown-currency offers remain excluded.
- Offline fixture tests for all adapters.
- Manual validation workflow runs offline tests, then at most four requests: Torob search, one Torob seller page, Digikala search, and Basalam search.
- Divar removed from current source registry and workflow.

## Still disabled / not yet validated
- Production collection and scheduling.
- Live validation of the Torob seller endpoint; current implementation is not yet probe-verified.
- Persistent storage and price history.
- Persistent product identity catalog and reviewed SKU-level deduplication; current matcher emits pair candidates only and never auto-merges.
- Opportunity scoring and MEVERD manager integrations.
- Commercial reuse permissions and long-term provider availability.

## Next steps
1. Obtain explicit approval for the manual validation workflow (offline tests + four bounded read-only requests).
2. Inspect real Torob seller-offer response and verify field semantics.
3. Cross-check seller names, availability, and price units against visible Torob pages.
4. Review cross-source pair candidates and refine thresholds with real examples.
5. Only then consider reviewed SKU mapping and persistence.
