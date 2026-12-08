# Product identity and SKU review layer

## Purpose
Create deterministic, evidence-preserving identity profiles from existing Torob, Digikala, and Basalam observations. The module emits pairwise review suggestions only; it does not merge observations, confirm SKUs, or contact sources.

## Extracted attributes
- Product family from a small explicit Persian phrase dictionary.
- Brand and model from structured product metadata first, then explicit title labels (for example, «برند ...» and «مدل ...»).
- Dimensions/specifications from recognized numeric-unit pairs with canonical units.
- Package quantity from explicit package/count phrases or structured metadata.
- Explicit variant descriptors such as transparent/matte.

Unknown values remain null. The extractor intentionally does not guess brand from arbitrary title tokens or infer packaging from price.

## Pair decision
- Different marketplace sources only.
- Any explicit conflict in family, brand, model, dimensions, package, or variant prevents a strong candidate.
- A strong candidate requires every core attribute (family, brand, model, dimensions, package) to be explicit and equal on both sides.
- Incomplete records enter manual review; they are not treated as identical.
- A deterministic fingerprint is emitted only for complete, conflict-free attribute sets. It is a candidate fingerprint, not a confirmed catalog key.
- Every output carries human_confirmation_required=true, auto_confirmed=false, and source_records_merged=false.

## Current limitations
- Phrase and unit dictionaries are intentionally small and require gradual expansion from real observed data.
- Multi-dimensional product titles may be incomplete or ambiguously formatted.
- Brand/model extraction from titles requires explicit labels; arbitrary token guessing is prohibited.
- This module does not perform transitive clustering, catalog persistence, price normalization, or opportunity scoring.
- Offline fixtures are authored for known cases; live marketplace coverage is not claimed.
