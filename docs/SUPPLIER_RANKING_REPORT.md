# Supplier ranking Excel report

## Purpose
Generate a Persian Excel workbook to identify the best evidenced sellers/suppliers for each product. The core objective is supplier discovery and offer comparison, not consumer-demand estimation.

## Usage
Install the optional workbook dependency and export from an existing trial artifact:

```bash
python -m pip install -e ".[reports]"
python scripts/export_supplier_report.py --input path/to/report.json --output supplier-ranking-report.xlsx
```

Input may be the trial `report.json` object (with an `observations` array) or `observations.json` array. The exporter is offline-only: no marketplace requests and no source-data mutation.

## Workbook sheets
1. **راهنما** — purpose, interpretation and limitations.
2. **رتبه‌بندی فروشندگان** — latest row per product + source + source-scoped seller; five manual evidence scores and formula-based ranking.
3. **پیشنهادهای فروش** — source offers and available seller, price, currency, availability, shipping and terms fields.
4. **وزن‌ها** — editable proposed weights.
5. **تاریخچه قیمت و موجودی** — seller observations included in the input, ordered by product, source, seller and time.

Offer and ranking sheets also label supply format as bulk, packaged, or unknown. A per-kilogram asking price is shown only when currency and mass basis are explicit; otherwise it stays blank. Exactly one explicit mass value is required. Multiple mass values, multipack/count wording, or unverified currency prevent normalization. A single explicit mass in a title such as «400 گرم» is enough to classify a packaged offer; bulk offers with an explicit mass such as «فله 2000 گرمی» are normalized against that mass. Bulk and packaged rankings are kept separate.

## Ranking safeguards

The workbook now adds an automatic **evidence-completeness score (0–100)** and an evidence-review priority rank. This score measures whether the record has a source URL, seller identity, product title, observation timestamp, interpretable price/currency, known availability, seller feedback, shipping/terms, and observation ID. It is not a commercial seller rating and must not be interpreted as proof of trustworthiness or supply quality.

Every offer is also labeled with a query/title relevance score and one of three statuses: relevant, needs review, or probably unrelated. These labels do not delete or suppress seller-bearing offers. Observations without seller identity remain in the canonical JSON/SQLite data, even though they are not supplier rows in the workbook.

Proposed editable weights: comparable price 35%, availability/capacity 20%, seller credibility 20%, shipping/terms 15%, evidence transparency 10%. These weights are not yet a binding company policy.

Scores are manually entered from 0 to 5 with evidence. The commercial final score and rank remain blank unless all five scores are entered and verification status is **تأییدشده**. The separate evidence-completeness score and review priority are calculated automatically, even while commercial verification is pending. Ranking is scoped to product + marketplace source + supply format. Seller names across sources are not automatically merged. Filter rank 1–10 to view the top ten; fewer are shown when evidence is insufficient.

Seller city, source record type, source-reported offer count, and seller price-reliability flag are retained when present. Unknown price currency, unit, package size, stock or shipping data are not inferred; source-declared unknown/needs-confirmation statuses are preserved. Asking prices are not verified transaction prices. A listing does not prove a completed sale, product quality or stable supply capacity.

The 2026-12-08 live trial contained 16 observations, of which 11 had seller objects and were exported as seller offers. Five observations without seller identity remain excluded from seller ranking rather than being presented as suppliers. The 11 seller-bearing records span different product titles, so this snapshot does not establish a meaningful cross-seller winner for one identical SKU. A single trial is only a snapshot. To examine price/availability changes, combine observations from multiple dated collection runs into a shared input. No seller contact, purchase or commercial action is performed.

## Dependency
`openpyxl` is an optional dependency under the `reports` extra; the collector core remains dependency-free.
