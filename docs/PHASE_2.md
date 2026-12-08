# Phase 2 — Market Opportunity Engine

## Objective
Turn validated marketplace observations into explainable, reviewable opportunity hypotheses. Phase 2 must not confuse listings with sales, unverified asking prices with comparable prices, or similarity candidates with confirmed SKU identity.

## Inputs and constraints
- Sources in scope: Torob, Digikala, and Basalam.
- Use only observations already collected through the bounded read-only adapters.
- Preserve original source payloads, source identifiers, URLs when available, and observation timestamps.
- Unknown currency, unit, package quantity, identity, or cost remains unknown; never fill gaps with estimates presented as facts.
- Divar remains excluded.
- No seller contact, purchasing, payment, listing publication, or other external commercial action.
- Production/scheduled collection stays disabled. Any workflow run requires explicit user approval.

## Work sequence

### 2.1 Product identity and SKU review
Create a deterministic identity layer that separates:
- product family (e.g. wide adhesive tape),
- brand,
- model/type,
- dimensions and technical specifications,
- package quantity and sale unit,
- exact SKU/variant when evidence supports it.

Rules:
- Keep source observations immutable.
- Emit candidate links with evidence and confidence.
- Conflicting specifications, brands, colors, variants, or package quantities block automatic confirmation.
- Ambiguous pairs enter a human-review queue.
- No automatic transitive clustering or silent merge.
- Store reviewer decision and rationale if/when a persistent review store is introduced.

### 2.2 Price comparability and normalization
Implementation is in PRICE_NORMALIZATION.md and src/meverd_market_intelligence/price_normalization.py.

A price is comparable only when:
- a human reviewer explicitly confirms the exact cross-source SKU;
- a numeric asking price and asking-price evidence exist;
- currency is explicit as IRR or IRT, from the canonical source field or explicit display text;
- availability is explicitly available;
- package quantity is positive and explicit;
- the sellable package unit is explicit and recognized (roll, sheet, piece, or device).

Rules:
- Canonical output currency is IRR, using the explicit conversion 1 IRT = 10 IRR. Raw amount, original currency, and display text are always retained in the decision output.
- Divide package price only by an explicit package quantity to produce price per sellable unit. Do not infer a unit from generic "عدد".
- Dimensions such as width and length remain SKU identity attributes; this version does not calculate price per meter or kilogram.
- Asking prices and verified transaction prices are never mixed.
- Unknown Torob seller currency/unit, unconfirmed SKU identity, unknown availability, or ambiguous package data block comparison with explicit reason codes.
- Normalization is a derived result; source observations are immutable.

### 2.3 Observation and price history
Implementation is in OBSERVATION_HISTORY.md and src/meverd_market_intelligence/observation_history.py.

- Preserve every unique source observation and its provenance; exact repeated snapshots remain in the observation ledger.
- Deduplicate only redundant derived change events, not source records.
- Emit first_seen, price_changed, availability_changed, and metadata_changed events; expose first_seen_at, last_seen_at, counts, and current state.
- Keep observation time, explicitly supplied collection time, and explicitly supplied source-reported update time separate.
- Group by source + source record ID, then source + source URL; if neither exists, use observation ID and do not guess cross-snapshot identity.
- Classify presence as present, disappeared, or unknown. Absence is disappeared only when an explicitly complete scan and matching non-empty scope ID are supplied; otherwise it remains unknown.
- Current implementation is deterministic and in-memory only. No database, file persistence, scheduler, or live request is introduced. Storage selection is deferred until backup/export and resource footprint are reviewed.

### 2.4 Opportunity signals and ranking
Implementation is in OPPORTUNITY_SIGNALS.md and src/meverd_market_intelligence/opportunity_signals.py.

- evaluate_opportunity() creates a deterministic, reviewable candidate from canonical observations and already-normalized quotes.
- Human SKU confirmation requires status=confirmed, a confirmed SKU ID, reviewer reference, and rationale.
- Quotes must map to observations in the candidate, use the same reviewed SKU, be explicitly comparable, and share IRR currency and sale unit. Duplicate quotes per observation are not double-counted.
- The 0–100 score measures evidence readiness only: human identity confirmation (20), multi-source coverage (20), comparable quotes (20), freshness (15), source provenance (15), and distinct seller coverage (10).
- The score is not a demand, probability-of-success, profit, ROI, or arbitrage score.
- Price dispersion is reported only as observed asking-price dispersion for comparable quotes, never as margin or buy/sell spread.
- Demand remains unknown and unit economics remain null until separate verified demand and sourced cost inputs exist.
- Output exposes observation IDs, source/time evidence, score components, rule version, rejected quote reasons, missing inputs, risks, and next action.

Do not calculate margin, profit, ROI, or working-capital needs until sourced cost, logistics, fees, tax, and other required inputs are available and timestamped. No invented defaults.

### 2.5 Human-review output
Produce a compact report/JSON export that lets a human inspect:
- candidate identity and supporting observations,
- price-comparability decisions and reasons,
- evidence freshness and quality,
- uncertainties and missing inputs,
- score components and the rule version used.

The report is advisory only. It cannot authorize purchases, seller contact, or other external actions.

## Acceptance criteria
1. Every proposed cross-source identity link has inspectable evidence and a review state.
2. Conflicting or incomplete SKU attributes cannot be silently merged.
3. Price comparison is blocked unless identity, currency, unit, package quantity, availability, and price kind meet the documented rules.
4. Raw values and normalized values are both retained; unknowns remain unknown.
5. History records preserve source provenance and timestamps and can distinguish repeated snapshots from actual changes.
6. Every opportunity signal can be reproduced from versioned rules and cited observations.
7. Listing counts and seller counts are never labelled as sales or proven demand.
8. No margin/profit claim is emitted without sourced, timestamped cost inputs.
9. No scheduled/production collection or external commercial action is enabled.
10. Offline tests cover identity conflicts, currency/unit/package mismatches, history deduplication, evidence freshness, and scoring gates before any live run is proposed.

## Out of scope
- Divar integration.
- Automatic product/SKU merges.
- Continuous scraping or scheduled collection.
- Seller messaging, negotiation, purchases, payments, or listing publication.
- Unsupported demand estimates or speculative margin calculations.
- MEVERD manager automation until the candidate contract and human approval boundary are stable.

## Phase 2 exit gate
A reviewed candidate can be traced from its opportunity signal back to immutable source observations, and every comparison/scoring decision explains which evidence was accepted, rejected, or missing. User approval is required before merging implementation changes or running workflows.
