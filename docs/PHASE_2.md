# Phase 2 — Market Opportunity Engine

## Objective
Turn validated marketplace observations into explainable, reviewable opportunity hypotheses. Listings are not sales; unverified asking prices are not comparable prices; similarity candidates are not confirmed SKU identity.

## Inputs and constraints
- Sources in scope: Torob, Digikala, and Basalam. Divar remains excluded.
- Use only observations already collected through bounded read-only adapters.
- Preserve source payloads, identifiers, URLs when available, and timestamps.
- Unknown currency, unit, package quantity, identity, or cost remains unknown.
- No seller contact, purchasing, payment, listing publication, or other external commercial action.
- Production/scheduled collection stays disabled. Any workflow run requires explicit user approval.

## 2.1 Product identity and SKU review
Implemented in `sku_identity.py`. It extracts explicit family, brand, model, dimensions, package quantity, and variant attributes. Pairwise suggestions expose conflicts and missing attributes. Strong candidates still require human confirmation. No transitive clustering, auto-confirmation, or source-record merge.

## 2.2 Price comparability and normalization
Implemented in `price_normalization.py`. A comparable asking price requires human-confirmed SKU identity, explicit IRR/IRT currency, available status, positive explicit package quantity, and a recognized sellable unit. IRT converts to IRR at 1:10 while raw fields remain available. Ambiguous values are blocked with reason codes. No margin or profit calculation.

## 2.3 Observation and price history
Implemented in `observation_history.py`. Histories preserve provenance and timestamps, deduplicate exact repeated observation IDs, and emit first-seen/price/availability/metadata events. Disappearance requires an explicitly complete scan with a matching non-empty scope ID. The derived history builder remains in-memory; durable source observations are available through the SQLite ledger documented in DURABLE_OBSERVATION_STORAGE.md.

## 2.4 Opportunity signals and ranking
Implemented in `opportunity_signals.py`. Signals require a reviewer reference and rationale for confirmed identity. Quotes must belong to candidate observations, match the confirmed SKU, use comparable IRR prices and a common sale unit. The 0–100 score measures evidence readiness only. Demand remains unknown and unit economics remain null.

## 2.5 Unified human-review pipeline
Implemented in `opportunity_pipeline.py` and documented in `OPPORTUNITY_REVIEW_PIPELINE.md`.

`build_opportunity_review_report()` integrates:
1. observation validation and deterministic ordering;
2. explicit SKU attribute extraction;
3. bounded cross-source pairwise identity suggestions;
4. in-memory observation history;
5. price normalization only for explicitly human-confirmed observation groups;
6. opportunity evaluation and deterministic ranking.

Unreviewed observations remain separate candidates. Review groups require a confirmed SKU ID, reviewer reference, and rationale; overlapping groups, duplicate SKU groups, unknown observation IDs, and conflicting duplicate observation IDs are rejected. Pairwise comparison limits are explicit and truncation is reported.

The JSON-compatible report includes source counts, identity evidence, pairwise review results, quote blockers, histories, candidates, ranking, and governance flags. It performs no network calls, persistence, scheduling, auto-merge, or commercial action. The optional SQLiteObservationStore provides a separate append-only durable ledger; callers explicitly load records from it and pass them to the report pipeline.

## Acceptance criteria
1. Every proposed identity link has inspectable attributes, conflicts, and review state.
2. Conflicting or incomplete SKU attributes cannot be silently merged.
3. Price comparison is blocked unless identity, currency, unit, package quantity, availability, and asking-price kind satisfy the documented rules.
4. Raw and normalized values remain distinct; unknowns remain unknown.
5. History preserves source provenance and timestamps; disappearance is never inferred from partial scans.
6. Opportunity signals are reproducible from versioned rules and source observations.
7. Listing and seller counts are never labelled as sales or proven demand.
8. No margin/profit claim is emitted without sourced, timestamped costs.
9. No scheduled/production collection or external commercial action is enabled.
10. Offline tests cover identity conflicts, price blockers, history, scoring gates, and full pipeline integration.

## Out of scope
- Divar integration; automatic SKU merges; continuous scraping; seller messaging; negotiation; purchasing; payments; listing publication.
- Unsupported demand estimates or speculative margin calculations.
- Automatic ingestion into persistent storage, remote/shared database hosting, scheduled collection, and MEVERD manager automation until their access, backup, and approval boundaries are separately approved.

## Phase exit gate
A reviewed candidate can be traced to immutable source observations, and every comparison/scoring decision explains accepted, rejected, and missing evidence. User approval is required before merging changes or running workflows.
