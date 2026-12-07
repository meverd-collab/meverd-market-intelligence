# Phase 1 — Core Engine and Canonical Data Contract

## Scope
- A zero-runtime-dependency Python package.
- Typed canonical market observation model.
- Conservative Persian/Arabic digit and title normalization.
- Explicit currency and asking-versus-transaction price distinctions.
- Deterministic evidence-quality checks.
- Unit-test source code.
- No source collectors, database, scheduler, AI model, or external actions.

## Acceptance criteria
1. All marketplace adapters can map source data into the same MarketObservation contract.
2. Original raw values and source provenance are retained.
3. Naive timestamps, invalid enums, negative prices, and malformed records are rejected.
4. Unknown currency and missing values remain explicit; no silent Rial/Toman conversion.
5. Quality checks flag missing provenance and stale observations.
6. No inference equates listing presence or asking price with sales or demand.
7. No network calls or external side effects occur in the core package.

## Execution status
Implementation files and test cases are committed to the foundation branch. Tests have intentionally NOT been executed. No GitHub Actions workflow has been created or run.

## Exit gate
Review source code and approve the architecture before enabling any test run or adding source-specific collectors.
