# Digikala Public JavaScript Asset Inspection

## Purpose

The previous bounded public-page probe received HTTP 200 from the public search URL, but the returned HTML was generic: no product links, no query text, and a 161-character `__NEXT_DATA__` payload with no product-like records.

This diagnostic inspects only JavaScript asset URLs explicitly linked by that public HTML page. It does not execute JavaScript, call discovered API routes, or attempt to reproduce browser sessions.

## Scope and limits

- Trigger: `workflow_dispatch` only; no schedule, push, pull-request, or cron trigger.
- One GET for the public search HTML page.
- At most three additional GETs for JavaScript assets linked by that HTML.
- JavaScript assets are accepted only when they use HTTPS, the `www.digikala.com` host, the `/_next/static/` path, and a `.js` suffix.
- Maximum 500 KB read per response; 12-second request timeout; three-minute job timeout.
- Redirects are not followed.
- No cookies, authentication, secrets, proxy, browser automation, retries, or persistence.
- Only short route/search-related string matches are printed; minified bundles are not dumped.
- No discovered endpoint is called by this workflow.

## Interpretation

A route string inside a JavaScript bundle is only a lead. It does not prove that the route is active, public, stable, permitted for automated collection, or capable of returning product search results. Any candidate route requires a separate, bounded and explicitly approved read-only validation before implementation.

A successful GitHub Actions job means only that the diagnostic completed. It does not mean Digikala data collection works.

## Current status

Digikala remains blocked for production collection. `collector_enabled` must remain false until a public, stable, permitted data path is demonstrated and the resulting records pass schema, product identity, price, freshness, and provenance checks.

## References

- Historical public network capture showing Digikala Next.js search chunk and API request patterns: https://urlscan.io/result/019604c9-aa8d-70a0-9437-27df3345dc99/
- The capture is historical and is used only as background context; the diagnostic discovers assets from the live HTML response instead.
