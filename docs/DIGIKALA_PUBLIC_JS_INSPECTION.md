# Digikala Public JavaScript Inspection

## Purpose

The public search HTML endpoint returned HTTP 200 but only a generic shell: no query-specific text, no product links, and no product records in its small `__NEXT_DATA__` payload. A first JavaScript inspection then downloaded the public build manifest, but selected only the manifest and two auxiliary manifests; it did not inspect the actual `/search` route chunk.

This revision corrects that selection error. It resolves the `/search` chunk path from the live `_buildManifest.js` linked by the public HTML page, then inspects that single public JavaScript chunk for search-related route strings and nearby context.

## Scope and limits

- Trigger: `workflow_dispatch` only; no schedule, push, pull-request, or cron trigger.
- Exactly three bounded GET requests when all stages are available: public search HTML, its linked build manifest, and one `/search` route chunk.
- Only HTTPS assets on `www.digikala.com` explicitly linked by the HTML or named in that manifest are considered.
- Maximum 500 KB read per response; 12-second request timeout; three-minute job timeout.
- Redirects are not followed.
- No cookies, authentication, secrets, proxy, browser automation, retries, or persistence.
- Only bounded route strings and short context snippets are printed; JavaScript bundles are not dumped.
- No discovered API route is called by this workflow.

## Interpretation

A route string inside a JavaScript bundle is only a lead. It does not prove that the route is active, stable, permitted for automated collection, or capable of returning product search results. Any candidate route requires a separate, bounded and explicitly approved read-only validation before implementation.

A successful GitHub Actions job means only that the diagnostic completed. It does not mean Digikala data collection works.

## Current status

Digikala remains disabled for production collection. `collector_enabled` must remain false until a public, stable, permitted data path is demonstrated and resulting records pass schema, product identity, price, freshness, and provenance checks.

## References

- Historical public network capture showing Digikala Next.js search chunks and API request patterns: https://urlscan.io/result/019604c9-aa8d-70a0-9437-27df3345dc99/
- Community-maintained Digikala MCP server documents public search and product-detail API route patterns; this is not official API documentation: https://github.com/rezashahnazar/digikala-mcp-server
