# Price normalization and comparability (Phase 2.2)

## Purpose
Convert a source asking price into an auditable IRR-per-sellable-unit value only when all required evidence is explicit. The normalizer returns a decision object; it never edits the original MarketObservation.

## Required gates
A price is comparable only when all of the following hold:
1. A human reviewer has assigned the same confirmed SKU identifier to the exact product across source records. Similarity scores and strong SKU candidates are not confirmation.
2. A numeric asking price exists and the evidence type is asking_price.
3. Currency is explicit as IRR or IRT, either in the canonical source field or in the original display text (ریال، تومان، تومن). A bare number is unknown.
4. Availability is explicitly available.
5. Package quantity is explicit and positive.
6. The sellable package unit is explicit and recognized (roll, sheet, piece, or device). Generic "عدد" without a known sellable unit is not guessed.

## Conversion
- Canonical comparison currency is IRR.
- 1 IRT = 10 IRR.
- The package amount is divided by the explicit package quantity to produce price per sellable unit.
- Dimensions such as width/length are retained as SKU identity attributes; this function does not convert a roll price into price per meter.
- Asking prices and verified transaction prices are never mixed.

## Output and auditability
normalize_comparable_price returns:
- comparable and blockers;
- observation ID, source, timestamp;
- raw amount, raw currency, and raw display text;
- normalized currency and package amount (only when gates pass);
- explicit package quantity and sellable unit;
- normalized price per unit;
- a versioned normalization rule label.

compare_normalized_prices accepts two normalized results only when they share the same confirmed SKU identifier, normalized currency, and sellable unit. The source observation and raw payload remain unchanged. Unknown values remain unknown. Torob seller prices with unverified currency remain blocked. No comparison is emitted for unconfirmed SKU identity, unknown availability, or ambiguous package units.

## Explicit limitations
- This is not a universal unit-conversion engine. It currently normalizes package-level asking prices to an explicit sellable count unit.
- It does not infer packaging from photos, seller names, category, marketplace conventions, or bare numeric values.
- It does not establish that a listing price is a completed sale, wholesale cost, or achievable purchase price.
- It does not calculate margin, profit, ROI, taxes, fees, or shipping.

## Offline acceptance coverage
Tests cover Toman-to-Rial and Rial preservation, explicit currency parsing from Persian display text, unknown-currency blocking, shared confirmed-SKU identity, same-unit comparison, Toman-to-Rial and Rial preservation, explicit currency parsing from Persian display text, unknown-currency blocking, asking-price evidence, availability, package quantity/unit gates, immutable source observations, and no mixing of verified transactions with asking prices.
