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

Offer and ranking sheets also label supply format as bulk, packaged, or unknown. Quantity normalization supports mass (g/kg), volume (ml/l), length (mm/cm/m), and count. It accepts one unambiguous quantity stated in the title or explicit structured package fields; bulk offers may also use an explicit structured sale unit such as kg. Mixed quantities, multiple quantities, ambiguous multipack/carton counts, unknown units, non-positive prices, unknown currencies, and non-asking price bases are blocked from normalization. All raw observations and prices are retained.

A normalized unit price is not automatically a comparable price. The engine builds a strict product-identity key from the title plus available structured brand, variant, grade, flavour, condition, material, model and specification fields. It separates bulk from packaged offers and groups only records with matching identity, marketplace source, quantity dimension/base unit, sale format, currency and asking-price basis. Seller identities are not merged across marketplaces. A row is marked eligible for price comparison only when at least two distinct sellers exist in that exact group. A lone row may display its normalized unit price for reference but is explicitly not comparison-eligible. Product variants such as «لواشک آلو» and «لواشک انار» remain separate even if their weights and currencies match.

The workbook exposes quantity, evidence source, confidence, pack-count ambiguity, normalized price, comparison group, distinct-seller peer count, eligibility and blocking reasons. The normalized price is the listed goods price only; it excludes shipping, volume discounts, taxes, minimum-order conditions and payment terms. It must not be interpreted as landed cost or a final procurement recommendation. Product-specific policy can be supplied with `--profile config/product_comparison_profile.example.json`; allowed quantity dimensions and accepted currencies can be configured, while conservative identity, pack ambiguity and peer-count safeguards remain enforced.

## Ranking safeguards

The workbook now adds an automatic **evidence-completeness score (0–100)** and an evidence-review priority rank. This score measures whether the record has a source URL, seller identity, product title, observation timestamp, interpretable price/currency, known availability, seller feedback, shipping/terms, and observation ID. It is not a commercial seller rating and must not be interpreted as proof of trustworthiness or supply quality.

Every offer is also labeled with a query/title relevance score and one of three statuses: relevant, needs review, or probably unrelated. These labels do not delete or suppress seller-bearing offers. Observations without seller identity remain in the canonical JSON/SQLite data, even though they are not supplier rows in the workbook.

Proposed editable weights: comparable price 35%, availability/capacity 20%, seller credibility 20%, shipping/terms 15%, evidence transparency 10%. These weights are not yet a binding company policy.

Scores are manually entered from 0 to 5 with evidence. The commercial final score and rank remain blank unless all five scores are entered and verification status is **تأییدشده**. The separate evidence-completeness score and review priority are calculated automatically, even while commercial verification is pending. Ranking is scoped to product + marketplace source + supply format. Seller names across sources are not automatically merged. Filter rank 1–10 to view the top ten; fewer are shown when evidence is insufficient.

Seller city, source record type, source-reported offer count, and seller price-reliability flag are retained when present. Unknown price currency, unit, package size, stock or shipping data are not inferred; source-declared unknown/needs-confirmation statuses are preserved. Asking prices are not verified transaction prices. A listing does not prove a completed sale, product quality or stable supply capacity.

The 2026-12-08 live trial contained 16 observations, of which 11 had seller objects and were exported as seller offers. Five observations without seller identity remain excluded from seller ranking rather than being presented as suppliers. The 11 seller-bearing records span different product titles, so this snapshot does not establish a meaningful cross-seller winner for one identical SKU. A single trial is only a snapshot. To examine price/availability changes, combine observations from multiple dated collection runs into a shared input. No seller contact, purchase or commercial action is performed.

## Dependency
`openpyxl` is an optional dependency under the `reports` extra; the collector core remains dependency-free.
