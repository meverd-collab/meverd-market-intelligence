# One-product paginated live trial

## Purpose
Run one manually requested, read-only product query through the Torob, Digikala, and Basalam adapters; collect every result exposed through the documented page interfaces; persist canonical observations; and produce an auditable Excel/JSON/SQLite report. The workflow is manual-only.

## Collection and pagination
- One query string, 2–120 characters.
- No fixed five-result cap and no fixed seller-offer cap.
- Torob: page-based search (page starts at 0, page size 50) until an empty/short page, a repeated page, or the emergency page guard. Seller details are requested for every discovered product key (up to the 1,000-product emergency guard), and each seller response is retained in full.
- Digikala through NestAPI: page starts at 1, 20 results per page, until an empty/short page, a repeated page, or the emergency page guard.
- Basalam through NestAPI: page starts at 1; continue until an empty page or a repeated page because the published endpoint documents `page` but not a page-size parameter.
- Emergency guards: at most 1,000 pages per source and at most 1,000 Torob product-detail seller probes. These are runaway-loop/request protections, not five- or twenty-result truncation. Reaching a guard marks the run partial, not complete.
- Repeated-page fingerprints prevent a provider that ignores pagination from duplicating the same page forever.
- Per-source report includes pages fetched, raw results, unique observations, and termination reason.
- 20-second timeout and 1 MB maximum response per request. Provider throttling, outages, or access restrictions can still interrupt collection; this is not a guarantee of every listing on a marketplace.

## Run from GitHub
1. Open Actions → **Product Live Trial (Manual, Read-only)**.
2. Select **Run workflow** and enter a product query.
3. Set `confirm_live_probe=NO` to run offline tests only; no marketplace request is sent.
4. Set `confirm_live_probe=YES` only when ready for the live, read-only requests.
5. Download the `meverd-product-trial` artifact after a live run.

The offline suite now includes multi-page tests that verify results beyond the previous caps, page termination, and repeated-page protection. The workflow runs offline tests before any optional live requests.

## Outputs
- `observations.sqlite3`: append-only SQLite ledger for the trial.
- `observations.json`: canonical observations with raw source payload and provenance.
- `report.json`: source status, pagination metrics, persisted records, identity suggestions, price blockers, and evidence-readiness candidates.
- `summary.md`: short human-readable readout.
- `supplier-ranking-report.xlsx`: Persian supplier workbook.

GitHub Actions runner storage is ephemeral. Workflow artifacts are retained for seven days; they are not a permanent database service. Download the SQLite file if it must be retained. Long-term storage needs a persistent host/volume and backup policy.

## Interpretation rules
- A search listing or seller count is not evidence of completed sales or demand.
- Asking prices remain asking prices. Currency and sale-unit ambiguity stays blocked.
- No SKU is auto-confirmed; cross-source matches are suggestions only.
- No margin, ROI, or profitability is calculated without verified acquisition, logistics, tax, platform fees, and operating costs.
- The live run is a data-quality and pipeline integration test, not a buy/sell recommendation.
- Collection is read-only: no seller contact, purchase, or commercial action.
