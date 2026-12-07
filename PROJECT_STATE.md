# MEVERD Market Intelligence — Project State

## Mission
Build a lightweight, evidence-first market intelligence engine for Iranian marketplaces. It collects permitted public observations, normalizes them, links comparable products, tracks changes, and produces auditable opportunity signals for MEVERD.

## Initial sources
- Torob
- Divar
- Digikala
- Basalam

Source integrations are independent. Availability and permitted access methods must be verified before implementation.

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
- No GitHub Actions, workflow dispatch, scheduled job, or other project run until the user has reviewed the proposed structure and explicitly authorized that specific run.
- Before any future run, disclose its purpose, expected resource consumption, external network activity, and possible side effects.
- No purchase, payment, account action, or external business commitment is authorized by this project.

## Current phase
Phase 1 — core engine and canonical data contract implemented in source; awaiting user review and authorized tests.

## Completed
- Repository initialized and foundation branch created.
- Minimal architecture, evidence rules, source registry, and JSON schemas added.
- Zero-runtime-dependency Python package scaffold added.
- Typed canonical observation, price, and quality models implemented.
- Strict validation for timestamps, enum types, availability, and finite non-negative prices.
- Conservative Persian/Arabic digit and title normalization added.
- Deterministic provenance, freshness, and evidence-consistency checks added.
- Local setup and test instructions documented.
- Unit-test source code expanded; not executed.
- Divar official Kenar Finder API route, X-API-Key authentication, and SEARCH_POST permission identified from the Divar-maintained Python SDK.
- Divar Finder request model inspected; documented fields are category, city, districts, and structured query filters. No free-text keyword field is documented.
- Divar access review added, including the general-merchandise search limitation.

## In progress
- User review of Phase 1 implementation.
- Authorized local or CI test run (not yet approved).
- Divar: obtain an authorized Kenar API key and confirm category coverage for the intended product-search use case.
- Digikala: bounded manual-only read-only probe prepared; redirect loop observed at DigiCDN Edge. No production collector enabled.
- Confirm permitted collection methods for remaining marketplaces before building adapters.

## Not started
- Production source collectors (including Divar and Digikala).
- Product identity matching across marketplaces.
- Price history storage.
- Opportunity scoring.
- MEVERD manager integrations.
- Any automated workflow or scheduled execution.

## Current execution status
No Divar workflow has been created or run. No Divar API request has been made by this project. All collectors remain disabled; global stop switch remains enabled.

## Next decision gate
Create a Divar Kenar application and API key with only SEARCH_POST permission, store the key as a repository secret (never in source/chat), and confirm whether the authorized Finder API supports the categories MEVERD needs. Only then prepare a bounded manual-only probe for separate review and explicit run approval.
