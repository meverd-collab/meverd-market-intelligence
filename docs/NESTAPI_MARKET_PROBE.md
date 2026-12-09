# NestAPI market-source validation

## Scope
This workflow validates only two NestAPI search endpoints:
- Digikala: /apis-1/search-digikala
- Basalam: /apis-1/search-basalam

Divar has been removed from the current source scope and this workflow. Torob remains a separate integration path.

## Execution
- Runs on pull requests targeting main and by manual workflow dispatch.
- Executes the offline Python unit-test suite first.
- Uses sequential GET requests for each source using the same query.
- Uses 20-second request timeouts and a 1 MB maximum response size per request.
- Digikala pagination follows documented `page` and `limit` parameters; Basalam pagination follows its documented `page` parameter.
- Attempts both sources even if one fails, then reports a failed/partial result.
- No schedule, pagination loop, retry, authentication, cookies, proxy, browser automation, stealth, or access-control bypass.
- No persistent writes or external business actions.

## Interpretation
A successful response confirms only that NestAPI returned parseable product observations for that query. It does not prove complete coverage, product identity equivalence across sources, sales, demand, commercial-use permission, an SLA, or production readiness.

Displayed prices remain asking prices. Missing IDs, URLs, and price fields are preserved as quality issues rather than fabricated.

## Operational status
The adapters are implemented, but production collection and scheduling remain disabled. Run this workflow only with explicit user approval. GitHub-hosted execution consumes Actions minutes.
