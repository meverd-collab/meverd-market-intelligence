# NestAPI market-source probe

## Purpose

A bounded, read-only diagnostic of NestAPI's documented search endpoints for:
- Digikala: `/apis-1/search-digikala`
- Basalam: `/apis-1/search-basalam`
- Divar: `/apis-1/search-divar`

## Execution controls

- Manual `workflow_dispatch` only; no schedule, push, pull-request, or automatic trigger.
- Exactly one query per source (three requests total), sequentially, with a one-second pause.
- Maximum five Digikala results, first Basalam page, maximum five Divar ads.
- Five-minute job timeout; 25-second request timeout.
- No login, cookies, tokens, proxies, browser automation, stealth, anti-bot bypass, pagination loop, or external actions.
- Only a small response sample and field names are printed for schema inspection.
- No production collection, persistence, price-history ingestion, or opportunity scoring is enabled.

## What this probe can establish

It can establish whether NestAPI currently responds, whether each upstream search endpoint returns usable JSON, and which fields are actually present in the returned records.

It does **not** establish completeness, accuracy, freshness, permission for commercial reuse, stability, or that listed items represent sales/demand. These require separate validation.

## Cost and approval

The workflow uses one GitHub-hosted runner job and makes at most three HTTP requests to NestAPI. It is not scheduled. Do not run it without explicit user approval. NestAPI currently describes its APIs as free, but that is the provider's statement and does not guarantee availability or an SLA.

## Integration decision gate

Do not replace the existing source adapters or enable automated collection until:
1. Live responses are inspected for all three sources.
2. Product/ad titles, IDs, prices, currency, URLs, seller/vendor fields, location, and timestamps are mapped only where actually present.
3. At least one query is cross-checked against the corresponding public source pages.
4. Rate limits, upstream terms, and commercial-use permission are clarified.

Torob is not included: no Torob search adapter was found in the published NestAPI service catalogue during this review. Keep the existing Torob path separate.
