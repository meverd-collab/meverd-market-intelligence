# MEVERD Market Statistics Design

## Purpose

Analyze all product groups present in one saved market report. This is an offline reporting step: it reads JSON and never makes marketplace requests.

## Fixed decisions

- Seller identity key: marketplace source + source seller ID. Do not merge sellers across Torob, Digikala, and Basalam based on matching names. If only a name is available, retain the row and mark identity as unverified.
- Bulk and packaged offers are separate statistical groups.
- IRR and IRT are separate; no implicit currency conversion.
- Only explicit, positive asking prices with a high-confidence sale quantity and known sale format enter comparable-price statistics.
- Source seller prices marked unreliable are excluded from statistical samples but remain visible as incomplete data.

## Product groups and samples

The analyzer reuses the current supplier exporter's comparison identity and comparison group. The comparison group includes product identity, quantity dimension, base unit, sale format, currency, price kind, and source. This prevents cross-source or bulk/packaged mixing.

For each group, the latest observed row per source seller is used as one independent seller-price sample. Repeated observations are not allowed to inflate the sample count. Rows with name-only seller identities remain available for review and are not counted as verified seller IDs.

## Unit presentation

The existing exporter normalizes quantities to g, ml, mm, or count. The statistical report presents prices per kg, liter, meter, or count, respectively. Raw price, raw currency, quantity evidence, source, observation ID, and source URL remain available in the standardized-data sheet. Currency conversion is not performed.

## Statistics

For each group, calculate sample count, minimum, maximum, arithmetic mean, median, Q1, Q3, IQR, sample standard deviation (when n >= 2), and median absolute deviation (MAD). Quartiles use linear interpolation at position (n-1)*p.

Tukey fences are Q1 - 1.5*IQR and Q3 + 1.5*IQR. Outlier classification is applied only when at least four independent seller-price samples exist. Outliers are labeled, not deleted. Both distributions (all valid samples and valid samples excluding flagged outliers) are reported.

## Workbook sheets

1. Market summary.
2. Bulk statistics.
3. Packaged statistics.
4. Price outliers.
5. Seller comparison.
6. Incomplete data, with explicit blockers.
7. Standardized data, retaining source traceability.

## Execution and governance

Run locally against an existing JSON file:

    python -m pip install -e ".[reports]"
    python scripts/analyze_market_report.py --input report.json --output market-statistics.xlsx

The manual product-trial workflow exports this workbook only when its existing live-trial confirmation input is YES. The analyzer itself is offline. No schedule, automatic collection, cross-source seller merge, seller contact, purchase, or payment is introduced.

## Known limitations

- Statistics describe observed asking prices, not verified transaction prices or demand.
- A statistical group is only as trustworthy as its product identity and explicit quantity evidence.
- Name-only seller identities are uncertain and are reported separately.
- Very small groups do not receive outlier classification.
- A low/high price may reflect quality, grade, delivery, minimum order, or other commercial differences not captured in the listing.
