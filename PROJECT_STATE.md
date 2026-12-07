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
Phase 1 — core engine and canonical data contract implemented in source; awaiting review and authorized tests.

## Completed
- Repository initialized.
- Initial README added.
- GitHub write access confirmed.
- Foundation branch created: `foundation/market-intelligence-v1`.
- Minimal architecture, evidence rules, source registry, and JSON schemas added.
- Zero-runtime-dependency Python package scaffold added.
- Typed canonical observation model implemented.
- Conservative Persian/Arabic digit and title normalization added.
- Deterministic evidence-quality checks added.
- Unit-test source code added (not executed).
- All newly created implementation files were read back from GitHub successfully.

## In progress
- User review of Phase 1 implementation.
- Static review of edge cases before any test execution.
- Confirm permitted collection methods for each marketplace before building adapters.

## Not started
- Source collectors.
- Product identity matching across marketplaces.
- Price history storage.
- Opportunity scoring.
- MEVERD manager integrations.
- Any automated workflow or scheduled execution.

## Current execution status
**No workflows or tests have been run.** This is intentional and remains locked pending explicit user approval.

## Next decision gate
Review the Phase 1 code and approve the structure. A separate explicit approval is required before the first test run. Source-specific collectors require a separate access review before implementation.
