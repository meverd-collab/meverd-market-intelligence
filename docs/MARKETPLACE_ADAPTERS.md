# Marketplace source adapters: Torob, Digikala, and Basalam

## Current source scope
The current source set is:
- Torob — native public search endpoint adapter.
- Digikala — NestAPI public JSON search adapter.
- Basalam — NestAPI public JSON search adapter.

Divar is excluded from the project scope and the validation workflow.

## Torob adapter
The Torob adapter uses one bounded GET request to:
- https://api.torob.com/v4/base-product/search/

It requests sequential public search pages with up to 50 cards per page, stopping at an empty/short page, a repeated page, a request error, or the explicit 1,000-page emergency safety ceiling. It records product title, product key when available, source URL, image, and the raw source price field.

Important limitations:
- The search-card price currency and sale unit are not confirmed by the endpoint contract used here. The adapter preserves the raw price but deliberately does not convert it into a canonical normalized price.
- The seller adapter uses the public seller endpoint for every distinct Torob product key returned by search. It preserves every seller-offer row returned by each response; no local 20/50-row truncation is applied. Seller identity, raw price, availability, source reliability flag, and raw payload are preserved. Numeric seller prices are stored with currency=unknown until independently confirmed. This is a technical adapter, not confirmation of official API support or commercial-use permission.
- Search-result presence does not prove a sale, demand, or stock availability.

## Digikala and Basalam
Both use NestAPI public JSON search endpoints. Digikala uses documented page/limit parameters (20 products per page); Basalam uses its documented page parameter. Both are paged sequentially until an empty/repeated page; Digikala also stops on a short final page. Each request retains the 20-second timeout and 1 MB response cap.

## Validation workflow
The manual trial uses sequential pagination and reports page counts and stop reasons for each source. A later-page failure does not discard already collected pages. Repeated pages are detected to prevent infinite loops. An emergency ceiling of 1,000 pages per source is reported explicitly if reached. Torob seller requests are made for each distinct returned product key, and all returned offers are preserved. No retries, login, cookies, proxies, browser automation, stealth, CAPTCHA handling, or access-control bypass.

## Governance
Production collection and scheduling remain disabled. The workflow is pull-request validation and manual dispatch only. Run only with explicit user approval. GitHub-hosted execution consumes Actions minutes.

## Evidence interpretation
- Listing presence is not sales or demand.
- Asking prices are not verified transaction prices.
- Torob search-card prices remain raw until currency/unit are verified.
- Missing fields are flagged, not fabricated.
- Commercial-use permission and provider availability are separate checks; technical reachability does not establish either.
