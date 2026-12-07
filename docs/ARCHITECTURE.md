# Minimal Architecture

## 1. Purpose and boundary
Market Intelligence is a read-only evidence collection and analysis service. It supplies normalized market observations and evidence-backed opportunity candidates to MEVERD. It does not purchase, contact sellers, publish listings, or execute commercial actions.

## 2. Current source scope

    Torob         Digikala       Basalam
      |              |              |
    Native API     NestAPI        NestAPI
    search         adapter        adapter
      |              |              |
      +--------------+--------------+
                     |
             Canonical observations
                     |
             Validation + provenance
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

Divar is not part of the current source scope.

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
An opportunity candidate is a hypothesis for human review, not an instruction to buy. It should include product identity and match quality, sources and observation window, observed prices and seller/listing coverage, demand evidence, competition indicators, missing inputs, risks, confidence, and a clear recommendation to investigate, monitor, or reject.

No margin or profit estimate may be presented as fact unless all required cost inputs are sourced and timestamped.

## 6. Source access policy
Before ongoing or commercial collection, verify source terms, provider terms, access guidance, rate limits, and commercial-use permission. Prefer official or explicitly permitted interfaces. Do not circumvent login walls, CAPTCHAs, anti-bot controls, or technical restrictions. If permitted access cannot be established, keep the adapter disabled and report the limitation.

## 7. Operational safety
- Collection is read-only.
- No secrets or personal data are committed to the repository.
- The validation workflow is pull-request validation and manual dispatch only; no schedule or automatic production collection exists.
- Resource limits, request pacing, retry ceilings, and a global stop switch are mandatory before automation.
- User approval is required for every execution run and every merge.

## 8. Deliberately deferred
Torob seller-offer fan-out, database, durable history store, scheduler, product matching, opportunity scoring, and MEVERD manager integrations remain deferred until source access and the smallest useful MVP are validated.
