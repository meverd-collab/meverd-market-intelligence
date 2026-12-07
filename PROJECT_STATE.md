# MEVERD Market Intelligence — Project State

## Mission
Build a lightweight, evidence-first market intelligence engine for Iranian marketplaces. It collects permitted public observations, normalizes them, links comparable products, tracks changes, and produces auditable opportunity signals for MEVERD.

## Current source scope
- Torob — existing separate path; requires continued access and quality review.
- Digikala — NestAPI search adapter implemented; previous approved probe returned HTTP 200 and product JSON.
- Basalam — NestAPI search adapter implemented; previous approved probe returned HTTP 200 and product JSON.
- Divar — excluded from current project scope.

## Non-negotiable data rules
- A listing, search result, or seller count is not proof of a completed sale or real demand.
- An advertised price is not a transaction price.
- Never fabricate prices, sales, demand, market share, costs, or margins.
- Every observation must retain source identity, source URL or source record identifier when available, collection time, and evidence quality.
- Missing, stale, conflicting, or weak evidence must be explicitly flagged.
- No bypassing authentication, CAPTCHAs, rate limits, or other access controls.

## Governance and execution policy
- Repository changes are prepared on feature branches.
- No merge without explicit user approval.
- No workflow, scheduled job, or other project run without explicit user approval.
- Before a run, disclose its purpose, expected resource consumption, external network activity, and possible side effects.
- No purchase, payment, account action, or external business commitment is authorized by this project.

## Implemented in this change
- Read-only NestAPI client for Digikala and Basalam only.
- Canonical mapping into MarketObservation.
- Bounded GET requests, 20-second request timeout, 1 MB response cap, maximum five Digikala results, first Basalam page only.
- Source-specific error reporting; one source failure does not prevent attempting the other.
- Unit tests using local fixtures; no network calls in unit tests.
- Manual / pull-request diagnostic workflow limited to two source requests.
- Divar removed from the source registry, canonical source enum, schema, and current architecture.

## Still disabled / not yet validated
- Production collection and scheduling.
- Persistent storage and price history.
- Cross-source product identity matching and deduplication.
- Opportunity scoring and MEVERD manager integrations.
- Commercial reuse permissions and long-term NestAPI availability.
- Torob integration into this package.

## Next steps
1. Review and merge this implementation.
2. Run the bounded unit + live endpoint workflow.
3. Inspect real records and cross-check a sample against source pages.
4. Only then design matching, deduplication, and persistence.
