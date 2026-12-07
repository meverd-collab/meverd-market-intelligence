# MEVERD Market Intelligence

A lightweight, evidence-first market intelligence engine for Iranian marketplaces.

Current source scope: **Torob, Digikala, and Basalam**. Divar is excluded.

## Core package
- Canonical market-observation contract.
- Isolated read-only adapter for each marketplace.
- Persian/Arabic digit normalization and conservative title normalization.
- Provenance, freshness, and evidence-quality checks.
- JSON Schemas for observations and opportunity candidates.

## Marketplace adapters

### Torob
Uses the public product search endpoint `/v4/base-product/search/`. One bounded GET request returns up to five search cards. Product key, title, source URL, image, and raw price are preserved.

Torob search-card price currency and sale unit are not independently confirmed by the endpoint contract used here. The adapter therefore does not normalize the raw number into a price quote. Seller-offer collection is implemented as a bounded one-product-page adapter; live validation is pending. Seller prices retain unknown currency/unit until independently verified.

### Digikala and Basalam
Use NestAPI public JSON search endpoints:
- Digikala: `/apis-1/search-digikala`
- Basalam: `/apis-1/search-basalam`

Both adapters use Python's standard library, one GET request per source, bounded response size and timeout, and preserve raw source records.

Technical reachability does not establish commercial-use permission, an SLA, complete coverage, or production readiness.

## Local setup
Requires Python 3.11 or newer.

    python -m venv .venv
    python -m pip install -e .
    python -m unittest discover -s tests -v

## Data integrity rules
- A listing or seller count is not proof of a completed sale or real demand.
- Asking prices are not verified transaction prices.
- Keep IRR and IRT distinct; never silently convert Rial and Toman.
- Preserve source references, timestamps, and raw observed values.
- Unknown values remain unknown; they are never replaced with fabricated estimates.
- Do not bypass authentication, CAPTCHAs, rate limits, or other access controls.

## Governance
All collection is read-only. Production collection and scheduled execution remain disabled. Every workflow run and merge requires explicit user approval.

Cross-source match suggestions are available through the conservative pair matcher; records are never auto-merged and price comparison requires matching verified currency. See PROJECT_STATE.md, docs/ARCHITECTURE.md, docs/MARKETPLACE_ADAPTERS.md, docs/CROSS_SOURCE_MATCHING.md, and docs/DATA_QUALITY.md.
