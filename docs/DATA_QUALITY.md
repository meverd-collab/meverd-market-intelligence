# Data Quality and Evidence Rules

## Evidence categories
- **Direct:** A source explicitly provides the fact being reported (for example, a displayed asking price).
- **Indirect:** A measurable signal may relate to a claim but does not prove it (for example, listing volume as a possible supply/competition signal).
- **Weak:** Incomplete, stale, ambiguous, or low-coverage evidence.
- **Conflicting:** Sources or observations disagree in a way that cannot yet be reconciled.

A direct observation of an asking price is still not direct evidence of a completed sale.

## Required checks
1. **Provenance:** source, source record identifier or URL when available, observation timestamp.
2. **Freshness:** age of the observation must be calculated relative to report time; stale observations are flagged, not silently reused.
3. **Completeness:** missing required fields are recorded as quality issues.
4. **Consistency:** currency, units, product identifiers, and price types must not be mixed silently.
5. **Duplication:** repeated observations of the same source record must be identified without erasing legitimate time-series changes.
6. **Identity matching:** uncertain product matches remain separate until supported by sufficient attributes.
7. **Conflict handling:** conflicting values are preserved with provenance; do not choose one without a documented rule.

## Confidence
Confidence is an evidence-quality assessment, not a probability of commercial success. It must consider:
- Source reliability and traceability.
- Recency and coverage.
- Completeness of product identity.
- Agreement or conflict across independent sources.
- Whether the evidence directly supports the stated claim.

Every confidence score must include a human-readable rationale. Scores must not be interpreted as sales probability, investment return, or profit probability.

## Forbidden inferences
- Listing count -> sales volume.
- Search rank -> market share.
- Asking price -> realized transaction price.
- Seller count -> actual supply capacity.
- Review count or rating -> current demand without additional evidence.
- Price spread -> profit margin without verified sourcing and operating costs.

## Reporting language
Use terms such as "observed", "listed", "asking price", "indirect signal", "not verified", and "insufficient evidence". Avoid stating "sold", "demand is high", "market share", or "profitable" unless the relevant direct evidence exists.

## Stop conditions
Do not produce a ranked opportunity recommendation when:
- Provenance is missing for material claims.
- Product identity is too uncertain.
- Observations are too stale for the decision.
- Currency or unit ambiguity changes the conclusion.
- Required costs are missing but profitability is being evaluated.

In those cases, report the missing evidence and the next validation step.
