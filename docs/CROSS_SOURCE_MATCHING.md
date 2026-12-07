# Cross-source product matching

## Purpose
Produce reviewable pair suggestions for matching Torob, Digikala, and Basalam observations. The matcher never merges source records or rewrites their identifiers.

## Matching policy
- Compare only observations from different marketplaces.
- Normalize Persian/Arabic digits, Arabic Yeh/Kaf, Unicode form, and whitespace.
- Compare meaningful title tokens using conservative containment and Jaccard similarity.
- Reject candidates when both titles expose conflicting numeric specifications, explicit colors, explicit brands, or known variant descriptors.
- High-confidence text candidates require a score of at least 0.82 and at least two meaningful tokens in the shorter title.
- Scores from 0.62 to 0.819 are review candidates.
- Lower scores are not surfaced by default.
- Matching is pairwise, not transitive clustering: a product cannot be pulled into a group through a weak intermediate match.
- No pair is automatically merged. Human review remains necessary to confirm SKU, pack size, color, model, and exact product equivalence.

## Price-comparison gate
Text identity and price comparability are separate decisions. The matcher permits a price comparison only when:
1. the pair is a high-confidence identity candidate;
2. both observations contain asking prices;
3. both currencies are explicitly known and identical (IRR or IRT).

This is only the currency/type gate. Package quantity, dimensions, seller condition, availability, freshness, and price unit still require validation. Torob seller prices remain currency/unit unknown, so they cannot currently pass the price-comparison gate.

## Output
Each pair result includes source record IDs, titles, similarity metrics, conflict reasons, status, and explicit auto_merged=false. Candidate output is a review queue, not a catalog merge.

## Known limitations
- Text-only matching cannot guarantee SKU equivalence.
- Brand and color conflicts are detected only when explicitly stated in the title.
- Some units and Persian spelling variants may not yet be normalized.
- Missing specifications are not treated as proof of equivalence.
- No sales, demand, market share, or profitability inference is made.
