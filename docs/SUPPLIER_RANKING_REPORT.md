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
3. **رتبه‌بندی فله** — sellers whose listing explicitly identifies the offer as bulk/loose.
4. **رتبه‌بندی بسته‌بندی** — sellers whose listing explicitly identifies a packaged offer.
5. **پیشنهادهای فروش** — source offers and available seller, price, currency, availability, shipping and terms fields.
6. **وزن‌ها** — editable proposed weights.
7. **تاریخچه قیمت و موجودی** — seller observations included in the input, ordered by product, source, seller and time.

## Ranking safeguards
Proposed editable weights: comparable price 35%, availability/capacity 20%, seller credibility 20%, shipping/terms 15%, evidence transparency 10%. These weights are not yet a binding company policy.

Scores are manually entered from 0 to 5 with evidence. The final score and rank remain blank unless all five scores are entered and verification status is **تأییدشده**. Ranking is scoped to product + marketplace source + explicitly identified offer format. Seller names across sources are not automatically merged. Filter rank 1–10 to view the top ten; fewer are shown when evidence is insufficient.

Offer format is classified as bulk, packaged, or unknown only when the source explicitly states it (for example, فله or بسته‌بندی). Unclear listings remain in the all-sellers sheet and are excluded from both dedicated format rankings. The offer format is also retained in the offer and history sheets.

Seller city, source record type, source-reported offer count, and seller price-reliability flag are retained when present. Unknown price currency, unit, package size, stock or shipping data are not inferred; source-declared unknown/needs-confirmation statuses are preserved. Asking prices are not verified transaction prices. A listing does not prove a completed sale, product quality or stable supply capacity.

The 2026-12-08 live trial contained 16 observations, of which 11 had seller objects and were exported as seller offers. Five observations without seller identity remain excluded from seller ranking rather than being presented as suppliers. The 11 seller-bearing records span different product titles, so this snapshot does not establish a meaningful cross-seller winner for one identical SKU. A single trial is only a snapshot. To examine price/availability changes, combine observations from multiple dated collection runs into a shared input. No seller contact, purchase or commercial action is performed.

## Dependency
`openpyxl` is an optional dependency under the `reports` extra; the collector core remains dependency-free.
