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

It requests one search page with a maximum of five results. It records product title, product key when available, source URL, image, and the raw source price field.

Important limitations:
- The search-card price currency and sale unit are not confirmed by the endpoint contract used here. The adapter preserves the raw price but deliberately does not convert it into a canonical normalized price.
- The adapter does not fetch seller offers. The existing experimental Torob seller research implementation in the central company repository is a separate, more expansive flow and requires a separate integration/review.
- Search-result presence does not prove a sale, demand, or stock availability.

## Digikala and Basalam
Both use NestAPI public JSON search endpoints. Each adapter makes one GET request, with a 20-second timeout and a 1 MB response cap. Digikala returns up to five requested products; Basalam reads its first page only.

## Validation workflow
The validation workflow:
1. Runs offline unit tests.
2. Sends one read-only request to Torob.
3. Sends one read-only request to Digikala and one to Basalam.
4. Reports each source independently and fails the run if any source fails.

Maximum: three source requests per manual probe. No retries, pagination loops, login, cookies, proxies, browser automation, stealth, or access-control bypass.

## Governance
Production collection and scheduling remain disabled. The workflow is pull-request validation and manual dispatch only. Run only with explicit user approval. GitHub-hosted execution consumes Actions minutes.

## Evidence interpretation
- Listing presence is not sales or demand.
- Asking prices are not verified transaction prices.
- Torob search-card prices remain raw until currency/unit are verified.
- Missing fields are flagged, not fabricated.
- Commercial-use permission and provider availability are separate checks; technical reachability does not establish either.
