# Minimal Architecture

## 1. Purpose and boundary
Market Intelligence is a read-only evidence collection and analysis service. It supplies normalized market observations and evidence-backed opportunity candidates to MEVERD. It does not purchase, contact sellers, publish listings, or execute commercial actions.

## 2. Data flow

```text
Torob   Divar   Digikala   Basalam
  |       |        |          |
  +-------+--------+----------+
                  |
          Source adapters
                  |
          Raw observations
                  |
       Validation + provenance
                  |
       Canonical normalization
                  |
       Product identity matching
                  |
       Observation history
                  |
       Evidence and signal analysis
                  |
       Opportunity candidate report
                  |
       MEVERD review / specialist managers
```

## 3. Minimal components
1. **Source adapters** — one isolated adapter per marketplace. Each adapter documents its permitted access method, fields, pagination behavior, and known limitations.
2. **Observation contract** — a shared record format that preserves raw source facts and collection metadata.
3. **Validation and normalization** — validates required fields, normalizes currency/units only when conversion is explicit, and never overwrites original source values.
4. **Product matching** — links records only when there is sufficient evidence; uncertain matches remain separate and are flagged.
5. **History** — stores timestamped observations so price and listing changes can be distinguished from one-time snapshots.
6. **Signal analysis** — derives candidate signals from observed facts and labels each inference with evidence and confidence.
7. **Reporting interface** — exports structured reports for review by MEVERD managers.

## 4. Canonical record principles
- Keep original source values alongside normalized values.
- Use ISO 8601 timestamps with timezone.
- Represent unknown values as null/unknown, never as zero.
- Keep currency explicit; do not silently convert Rial and Toman.
- Keep asking price distinct from verified transaction price.
- Keep listing count distinct from sales volume.
- Attach evidence references to every derived claim.

## 5. Opportunity candidate requirements
An opportunity candidate is a hypothesis for human review, not an instruction to buy. It should include:
- Product or service identity and match quality.
- Sources and observation window.
- Observed prices and seller/listing coverage.
- Demand evidence, with direct versus indirect evidence distinguished.
- Competition indicators and their limitations.
- Missing inputs needed for unit economics.
- Risks, confidence, and a clear recommendation to investigate, monitor, or reject.

No margin or profit estimate may be presented as fact unless all required cost inputs are sourced and timestamped.

## 6. Source access policy
Before implementing an adapter, verify the source's current terms, robots/access guidance, public endpoints or documented interfaces, and rate limits. Prefer official or explicitly permitted interfaces. Do not circumvent login walls, CAPTCHAs, anti-bot controls, or technical restrictions. If permitted access cannot be established, mark the adapter blocked and report the limitation.

## 7. Operational safety
- Collection is read-only.
- No secrets or personal data are committed to the repository.
- No workflow is enabled or run during the foundation phase.
- Resource limits, request pacing, retry ceilings, and a global stop switch must be designed before automation.
- User approval is required for every execution run and every merge.

## 8. Deliberately deferred
The foundation does not select a scraping framework, database, scheduler, cloud provider, or AI model. Those choices are deferred until source access and the smallest useful MVP are validated. This avoids unnecessary dependencies and recurring costs.
