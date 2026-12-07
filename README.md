# MEVERD Market Intelligence

A lightweight, evidence-first market intelligence engine for Iranian marketplaces.

Current source scope: **Torob, Digikala, and Basalam**. Divar is excluded from this project scope.

## Core package

- Canonical market-observation contract.
- Explicit source, record, evidence, price, and quality types.
- Persian/Arabic digit normalization and conservative title normalization.
- Deterministic provenance, freshness, and evidence-consistency checks.
- JSON Schemas for observations and opportunity candidates.

## Digikala and Basalam adapters

Read-only adapters are implemented for the two verified NestAPI search endpoints:

- Digikala: /apis-1/search-digikala
- Basalam: /apis-1/search-basalam

The adapters use Python's standard library only, issue one GET request per selected source, cap response size, preserve raw source records, and normalize results into MarketObservation. They do not authenticate, use cookies/proxies, bypass access controls, paginate, or write data to an external system.

NestAPI returned HTTP 200 with product data for the approved test query. This confirms a working test path, not commercial-use permission, an SLA, complete coverage, or production readiness. Production collection remains disabled.

## Local setup

Requires Python 3.11 or newer.

    python -m venv .venv
    python -m pip install -e .
    python -m unittest discover -s tests -v

## Data integrity rules

- A listing or seller count is not proof of a completed sale or real demand.
- Displayed prices are asking prices unless transaction evidence is verified.
- Keep IRR and IRT distinct; never silently convert Rial and Toman.
- Preserve source references, timestamps, and raw observed values.
- Unknown values remain unknown; they are never replaced with fabricated estimates.
- Do not bypass authentication, CAPTCHAs, rate limits, or other access controls.

## Governance

All collection is read-only. Production collection and scheduled execution remain disabled. Every workflow run and merge requires explicit user approval.

See PROJECT_STATE.md, docs/PHASE_1.md, docs/ARCHITECTURE.md, and docs/NESTAPI_ADAPTERS.md.
