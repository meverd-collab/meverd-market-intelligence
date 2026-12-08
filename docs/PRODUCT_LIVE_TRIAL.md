# One-product live trial

## Purpose
Run one bounded, read-only product query through the existing Torob, Digikala, and Basalam adapters; persist canonical observations in SQLite; and produce an auditable report. The workflow is manual-only and requires the explicit \`confirm_live_probe=YES\` input.

## Current execution limits
- One query string, 2–120 characters.
- Up to 5 search observations per marketplace.
- Torob: one search request and at most one seller-offer request for the first returned item with a source key; seller rows capped at 20.
- Digikala: one first-page search request, up to 5 requested results.
- Basalam: one first-page search request, up to 5 requested results (the provider may return more; the existing adapter preserves its returned records).
- 20-second request timeout and 1 MB maximum response per request.
- No retries, pagination, browser automation, authentication, cookies, proxies, or access-control circumvention.
- No scheduled execution, writes to marketplaces, seller contact, purchase, or commercial action.

## Run from GitHub
1. Open Actions → **Product Live Trial (Manual, Read-only)**.
2. Select **Run workflow**.
3. Enter one new product query in Persian.
4. Set \`confirm_live_probe\` to **YES** only when ready for the bounded external requests.
5. Download the \`meverd-product-trial\` artifact after completion.

The workflow first runs the existing offline test suite and the isolated product-trial tests. Only if those pass does it send the bounded marketplace requests.

## Outputs
- \`observations.sqlite3\`: append-only SQLite ledger for the trial.
- \`observations.json\`: canonical observations with raw source payload and provenance.
- \`report.json\`: source status, persisted records, identity suggestions, price blockers, history, and evidence-readiness candidates.
- \`summary.md\`: short human-readable readout.

GitHub Actions runner storage is ephemeral. The workflow artifact is retained for seven days; it is not a permanent database service. Download the SQLite file if it must be retained. For long-term automatic operation, a stable persistent host/volume and backup policy must be approved separately.

## Interpretation rules
- A search listing or seller count is not evidence of completed sales or demand.
- Asking prices remain asking prices. Currency and sale-unit ambiguity stays blocked.
- No SKU is auto-confirmed; cross-source matches are suggestions only.
- No margin, ROI, or profitability is calculated without verified acquisition, logistics, tax, platform fees, and operating costs.
- The first live run is a data-quality and pipeline integration test, not a buy/sell recommendation.
