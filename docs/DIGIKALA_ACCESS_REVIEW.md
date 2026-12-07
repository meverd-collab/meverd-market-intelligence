# Digikala access review — bounded read-only probe

## Purpose

Determine whether Digikala's public product search and product-detail JSON responses can supply reliable, source-attributed listing observations for MEVERD Market Intelligence.

## Candidate routes

The following routes are reported in public technical references:

- Search: `GET https://api.digikala.com/v1/search/?q=<query>`
- Product details: `GET https://api.digikala.com/v2/product/<product_id>/`

These are candidate interfaces, not a claim that Digikala publishes or guarantees them as a supported public API. The current response schema, availability, rate limits, and permission for ongoing or commercial collection have not yet been verified.

## Bounded probe

The manual-only workflow `.github/workflows/digikala-readonly-smoke.yml` is deliberately limited to:

- One search request per manual run.
- At most three product-detail requests.
- A 15-second timeout per request and a 1 MB response-body limit.
- HTTP GET only; no login, cookies, account endpoints, or state-changing calls.
- No schedule, push trigger, cron, or automatic dispatch.
- No persistent storage or secrets.
- Read-only repository permission.

The workflow only inspects product identifiers, titles, response keys, and selected price/variant fields. It does not claim that a listing represents a sale or demand.

## Required review after an authorized run

1. Confirm search and detail HTTP status codes.
2. Identify the actual product-array path and stable product identifier.
3. Inspect the exact price representation and currency (Rial versus Toman).
4. Determine whether product details expose seller/variant offers and stock state.
5. Check pagination and whether results are complete or sampled.
6. Review current Digikala terms, robots guidance, and any documented rate limits before any recurring or commercial collection.

## Safety and evidence constraints

- Do not bypass authentication, CAPTCHA, rate limits, or other access controls.
- Do not treat rating, review count, seller count, or listing count as completed sales.
- Keep advertised prices separate from transaction prices.
- Preserve raw response provenance, collection timestamp, currency, and source URL.
- Do not enable a production collector until both schema and permitted access are verified.
