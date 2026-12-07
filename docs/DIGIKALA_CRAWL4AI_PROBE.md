# Digikala Crawl4AI Read-only Probe

## Purpose

This is a separate, bounded diagnostic of the public Digikala search page using the open-source Crawl4AI browser crawler. It complements the existing direct-HTTP/API probes; it does not replace them.

Earlier direct JSON routes returned same-URL HTTP 307 responses. The public HTML route returned HTTP 200 but only a generic shell without query-specific product records. The first public JavaScript asset inspection selected auxiliary manifests instead of the search page chunk. Crawl4AI is being evaluated as a browser-rendered path to see whether product links and visible price text appear after the page loads.

## What the workflow does

- Manual `workflow_dispatch` only. No push, pull-request, schedule, or cron trigger.
- Installs pinned `crawl4ai==0.9.6` and its Chromium browser on the GitHub-hosted runner.
- Navigates to exactly one public Digikala search URL for the supplied query.
- Checks `robots.txt` before crawling.
- Waits for DOM content and then a short fixed hydration delay.
- Parses at most 2,000,000 characters of returned HTML.
- Reports at most five candidate product links with visible title, product ID when recognizable, URL, and price mentions when present.
- Does not use an LLM, external model API, credentials, cookies, proxy, stealth mode, anti-bot options, retries, deep crawling, pagination, or data persistence.
- Does not purchase, add to cart, contact sellers, or perform any external action.

The browser may request page resources (scripts, styles, and images) as part of a normal page navigation. The workflow makes one navigation target; it is not a one-network-request guarantee.

## Resource and cost controls

- One search page per manual run.
- Maximum five product candidates in logs.
- 45-second page timeout and 10-minute job timeout.
- No recurring execution.
- Installation and browser setup consume GitHub Actions minutes; do not run until the user explicitly approves and Actions quota/cost is acceptable.

## Interpretation

A successful Crawl4AI job means only that the browser crawl completed. Candidate links and price mentions are unverified observations, not proof of sales, demand, seller stock, or commercial viability. Product identity, price type, currency/unit, duplicates, freshness, and provenance must be validated before records enter the canonical market dataset.

If robots rules disallow the target, or the site blocks/does not render results, the probe must report that outcome and stop. It must not attempt to bypass access controls.

## Production status

This is diagnostic only. The production Digikala collector remains disabled. No scheduled collection, database persistence, or downstream manager dispatch is enabled by this workflow.

## References

- Official Crawl4AI repository: https://github.com/unclecode/crawl4ai
- Official installation guide: https://docs.crawl4ai.com/basic/installation/
- Browser and crawler configuration: https://docs.crawl4ai.com/core/browser-crawler-config/
- Crawl result / async crawler API: https://docs.crawl4ai.com/api/async-webcrawler/
