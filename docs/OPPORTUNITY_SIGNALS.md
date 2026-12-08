# Opportunity signals and evidence-readiness ranking (Phase 2.4)

## Purpose
Turn a reviewer-confirmed product identity and its source observations into a compact, reproducible investigation queue. The score ranks evidence readiness, not commercial attractiveness, demand, profit, or ROI.

## API
`evaluate_opportunity(observations, normalized_quotes, review_decision, as_of, max_age_days=30)`

A valid review decision must include:
- `status: "confirmed"`
- non-empty `confirmed_sku_id`
- non-empty `reviewer_reference`
- non-empty `rationale`

A normalized quote is accepted only when it is marked comparable, belongs to one of the supplied observations, uses the same reviewer-confirmed SKU, has IRR currency, a sale unit, and a valid non-negative per-unit amount. Duplicate quotes for the same observation are not double-counted.

## Readiness score (0–100)
| Component | Points | Rule |
|---|---:|---|
| Human-confirmed identity | 20 | Explicit reviewer attestation with reference and rationale |
| Multi-source coverage | 20 | At least two marketplace sources |
| Comparable price evidence | 20 | At least two comparable quotes on the same currency and sale-unit basis |
| Freshness | 15 | Latest observation is within the configured age window and not future-dated |
| Source provenance | 15 | Every observation has source record ID or source URL |
| Seller coverage | 10 | At least two distinct seller identifiers/names are explicitly present |

This score is deliberately not a profit or opportunity-probability score. A high score only means the evidence is sufficiently complete to justify business review.

Candidates can be ordered with `rank_opportunities(candidates)`. It sorts by readiness score descending, then candidate ID for stable tie-breaking, validates the score contract, rejects duplicate IDs, and returns copies with rank and ranking-rule version. It does not mutate input candidates.\n\n## Price dispersion
When at least two comparable quotes share the same confirmed SKU, IRR currency, and sale unit, the engine reports minimum/maximum asking price per unit and observed asking-price dispersion. This is not a buy/sell spread, margin, arbitrage opportunity, or expected return. No acquisition cost or logistics assumptions are inserted.

## Demand and unit economics
- Demand is always `unknown` in this phase because the available marketplace listing/seller observations do not verify completed sales.
- Seller/listing counts are reported only as coverage/competition context.
- Unit economics remain null. No margin, ROI, working-capital, or cash-cycle calculation is attempted without sourced, timestamped acquisition, logistics, tax, fee, and operating-cost inputs.

## Next actions
- `human_review`: no sufficiently documented human SKU confirmation.
- `monitor`: evidence is stale or only partially complete.
- `investigate`: evidence is fresh and the identity/price/source gates warrant human commercial research.
- `reject`: no observations were supplied.

## Safety and determinism
- Source observations are immutable; the function only derives a candidate.
- Conflicting duplicate observation IDs raise an error.
- Unknown evidence stays unknown; invalid/unmatched/duplicate quotes are rejected with reason codes.
- Candidate IDs and score components are deterministic and versioned.
- No live requests, persistence, scheduled collection, seller contact, purchasing, or external action is performed.
