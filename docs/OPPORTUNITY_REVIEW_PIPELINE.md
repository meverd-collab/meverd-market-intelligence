# Opportunity Review Pipeline — Phase 2.5

## Purpose
`build_opportunity_review_report()` connects the existing Phase 2.1–2.4 components into one deterministic, offline report. It accepts canonical observations already collected by an approved process; it does not collect data itself.

## Input
- `observations`: iterable of canonical `MarketObservation` objects.
- `reviewed_groups`: optional explicit human decision ledger. Each entry contains `observation_ids` and a `decision` with `status=confirmed`, `confirmed_sku_id`, `reviewer_reference`, and a non-empty `rationale`.
- `as_of`: timezone-aware report timestamp.
- `max_age_days`: freshness window (default 30).
- `max_identity_pairs`: maximum cross-source pair comparisons (default 5,000). Truncation is explicitly reported.

## Processing sequence
1. Validate and deterministically order observations; reject conflicting duplicate observation IDs.
2. Extract explicit SKU attributes for each observation.
3. Produce bounded cross-source pairwise identity suggestions. Suggestions never confirm identity or merge source records.
4. Build in-memory observation histories with the existing provenance and disappearance safeguards.
5. Normalize asking prices only inside explicitly human-confirmed groups. Unreviewed observations remain separate candidates and their prices are blocked.
6. Evaluate evidence-readiness signals and rank candidates deterministically.

## Output
The JSON-compatible report contains:
- input and source counts;
- per-observation identity extraction and pairwise review suggestions;
- raw and normalized quote audit records, including blockers;
- in-memory observation history;
- candidate signals and ranked candidates;
- governance flags and score interpretation.

## Safety and limitations
- No automatic SKU confirmation, transitive clustering, or source-record merge.
- No inferred currency, package unit, availability, demand, sales, costs, margin, ROI, or profit.
- Evidence-readiness score is not a business-success probability or profitability score.
- History is in-memory only; no database or durable export is introduced.
- No network calls, scheduled execution, seller contact, purchasing, or other commercial actions.
- The report is a review artifact, not authorization to act.

## Example
```python
from datetime import datetime, timezone
from meverd_market_intelligence import build_opportunity_review_report

report = build_opportunity_review_report(
    observations,
    reviewed_groups=[{
        "observation_ids": ["torob-observation-1", "digikala-observation-9"],
        "decision": {
            "status": "confirmed",
            "confirmed_sku_id": "sku-reviewed-001",
            "reviewer_reference": "review-ticket-17",
            "rationale": "Brand, dimensions and package were checked against source evidence.",
        },
    }],
    as_of=datetime.now(timezone.utc),
)
```
