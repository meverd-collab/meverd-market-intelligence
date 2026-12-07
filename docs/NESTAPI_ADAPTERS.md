# NestAPI adapters: Digikala and Basalam

## Scope
This integration supports only:
- Digikala: GET /apis-1/search-digikala
- Basalam: GET /apis-1/search-basalam

Divar is intentionally excluded. Torob remains a separate existing workstream and is not modified by these adapters.

## What was verified
For the approved query "چسب پهن", NestAPI previously returned HTTP 200 and JSON product data for both Digikala and Basalam. The same probe received HTTP 403 from the Divar endpoint; the Divar endpoint and all Divar-specific configuration have therefore been removed from the current implementation.

A successful NestAPI response establishes technical reachability for that test, not permission for commercial reuse, an availability guarantee, complete coverage, or proof of demand.

## Adapter behavior
- Python standard library only; no runtime third-party dependency.
- One GET request for each selected source.
- 20-second request timeout.
- Maximum response size: 1 MB.
- Digikala: at most five returned records requested.
- Basalam: first page only; the provider may return more than five records on that page.
- No authentication, cookies, browser automation, proxy, stealth, retries, pagination loop, or access-control bypass.
- Every raw source product is retained in the canonical observation.
- Prices are marked as asking prices, never verified transaction prices.
- Digikala uses the explicit toman field when present, otherwise the explicit rial field.
- Basalam numeric prices are marked IRT only when the provider's formatted price text explicitly contains تومان/تومن; otherwise currency remains unknown.
- Missing source URLs or identifiers are retained as quality issues rather than fabricated.

## Output
Each product becomes a MarketObservation with source ID, observed timestamp, product title/image, seller/vendor fields, asking price when usable, availability, raw source record, and quality issues.

## Validation limits
Product title similarity, cross-source identity matching, deduplication, historical price movement, and demand are not inferred by these adapters. Those are separate stages. A listing or review count is not proof of completed sales or demand.

## Operational state
Production collection remains disabled. The workflow is pull-request validation plus manual dispatch only; it is bounded to two GET requests and runs unit tests before making live requests.
