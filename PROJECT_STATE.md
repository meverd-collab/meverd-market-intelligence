# MEVERD Market Intelligence — Project State

## Mission
Build a lightweight, evidence-first market intelligence engine for Iranian marketplaces. It collects permitted public observations, normalizes them, links comparable products, tracks changes, and produces auditable opportunity signals for MEVERD.

## Current source scope
- Torob — bounded public search and seller-offer adapters implemented and live-probed.
- Digikala — bounded NestAPI search adapter implemented and live-probed.
- Basalam — bounded NestAPI search adapter implemented and live-probed.
- Divar — explicitly excluded from the current source scope and validation workflow.

## Collector phase status
Completed with documented limitations as of approved manual validation run 47983081770. That run passed 42/42 offline tests, returned 5 Torob results, 9 seller offers across 8 shops, 5 Digikala results, and 25 Basalam first-page results, with no source request failures. It does not establish full coverage, commercial-use permission, sales/demand, or verified price comparability.

## Phase 2 — Market opportunity engine
Current work order: (1) product identity/SKU review, (2) comparable price normalization, (3) timestamped observation history, (4) explainable opportunity signals, (5) human-review report.

### 2.1 Product identity/SKU review — prepared on feature branch
- Branch: phase2/sku-identity-review-layer
- Adds deterministic identity extraction and pairwise review suggestions.
- Extracts only explicit product-family phrases, structured/explicit brand and model, recognized dimensions, explicit package quantity, and variant descriptors.
- Missing attributes remain unknown. Conflicts block strong candidates.
- Strong candidates still require human confirmation.
- No transitive clustering, auto-confirmation, source-record merge, live source request, or workflow execution.
- Nine focused offline unit tests were added. They have not yet been executed in a local project checkout or GitHub Actions.

## Non-negotiable data rules
- Never fabricate prices, sales, demand, market share, costs, or margins.
- Preserve source identity, source URL or record ID, collection time, and raw evidence.
- Keep IRR and IRT distinct; asking prices are not verified transactions.
- No bypassing authentication, CAPTCHAs, rate limits, or access controls.

## Governance and execution policy
- Changes are prepared on feature branches.
- No merge without explicit user approval.
- No workflow, scheduled job, or project run without explicit user approval.
- Production and scheduled collection remain disabled.
- No purchase, payment, seller contact, or external business commitment is authorized.

## Still disabled / not implemented
- Production collection and scheduled execution.
- Persistent reviewed product identity catalog.
- Durable observation/price-history storage.
- Opportunity scoring and MEVERD manager integrations.
- Any automated commercial action.

## Next action
Review the proposed SKU identity implementation and its tests. Any workflow run and merge requires separate explicit user approval.
