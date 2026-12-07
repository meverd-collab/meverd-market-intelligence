# Phase 1 — Core Engine and Canonical Data Contract

## Delivered scope
- Zero-runtime-dependency Python package (Python 3.11+).
- Typed canonical observation, price, and quality models.
- Strict checks for timezone-aware timestamps, enum types, availability, and price values.
- Conservative Persian/Arabic digit normalization and Unicode/title normalization.
- Explicit separation of asking prices and verified transaction prices.
- Deterministic provenance, freshness, and evidence-consistency assessment.
- JSON Schemas for market observations and opportunity candidates.
- Unit-test source code covering normalization, serialization, invalid values, provenance, and freshness.
- Local installation and test instructions.

## Deliberately excluded
- Marketplace collectors and network access.
- Database, history store, scheduler, and AI model.
- Product matching and opportunity scoring.
- MEVERD manager integrations.
- GitHub Actions and automatic execution.

## Acceptance criteria
1. Every adapter can map source data into the same MarketObservation contract.
2. Raw source facts and provenance fields remain available.
3. Naive timestamps, invalid enum values, negative/non-finite prices, and malformed records are rejected.
4. Unknown currency and missing values remain explicit; there is no silent Rial/Toman conversion.
5. Quality checks flag missing provenance, stale/future observations, and evidence/price-kind conflicts.
6. Listing presence and asking prices are never represented as verified sales or demand.
7. The core performs no network calls or external side effects.
8. The package can be installed locally using the documented editable-install command.

## Verification status
Source files and test cases are committed to the foundation branch and read back for review. Unit tests have intentionally NOT been executed. This is a prepared implementation, not a runtime-verified release.

## Exit gate
User reviews Phase 1 changes. A separate explicit approval is required before any test run. Source-specific collectors require a separate access review before implementation.
