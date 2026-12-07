# Divar Access Review

## Decision

Use the official Divar Kenar Open Platform Finder API as the only candidate integration path for the first Divar probe. Do not use undocumented website endpoints or browser-session scraping.

## Official interface evidence

The Divar-maintained Python SDK documents:

- API host: `https://open-api.divar.ir`
- Search operation: `POST /v2/open-platform/finder/post`
- Required API-key permission: `SEARCH_POST`
- API-key header name: `X-API-Key`
- The API returns published classified posts and documents that results are ordered by last modification.

Official references:

- SDK repository: https://github.com/divar-ir/kenar-sdk-python
- Finder API: https://github.com/divar-ir/kenar-sdk-python/blob/main/docs/FinderApi.md
- Search request model: https://github.com/divar-ir/kenar-sdk-python/blob/main/docs/FinderSearchPostsV2Request.md
- Search filter model: https://github.com/divar-ir/kenar-sdk-python/blob/main/docs/FinderSearchQuery.md
- Kenar developer entry point: https://divar.ir/

## Verified request model and limitation

The SDK's `FinderSearchPostsV2Request` model documents these optional top-level fields:

- `category` (string)
- `city` (string)
- `districts` (list of strings)
- `query` (structured `FinderSearchQuery` object)

The documented `FinderSearchQuery` object contains structured filters such as brand/model, credit, parking, production year, rent, rooms, size, and usage. It does **not** document a free-text keyword field.

Therefore, the official Finder API is a verified candidate for structured category/city/filter searches, but its suitability for general merchandise keyword discovery is not established by the published request model. Do not invent a `q` or `keyword` property. First probe must be designed only after confirming a valid category/city combination and whether the authorized application can access the intended categories.

## Credential prerequisite

Before any request can be made, the user must:

1. Register/sign in to the Divar Kenar developer panel.
2. Create an application.
3. Create an API key for that application.
4. Ensure the application key has only the `SEARCH_POST` permission.

The key must be stored as a GitHub Actions repository secret named `DIVAR_API_KEY` (or supplied through another approved secret manager). It must never be written to source files, workflow output, logs, commits, or issues. Do not send the key in chat.

## Probe boundary (not yet implemented or run)

After the credential prerequisite is met and the user explicitly approves a separate run, prepare a manual-only, read-only probe with:

- One POST request to the documented Finder endpoint.
- One minimal payload containing only verified fields; no guessed free-text field.
- A short request timeout and strict response-size cap.
- No pagination in the first probe.
- No retries, proxy rotation, cookies, browser impersonation, or access-control bypass.
- Redacted diagnostics only; never print request headers or secrets.
- No persistent listing data in the first probe.
- No schedule, cron, push trigger, or production collector.

## Evidence interpretation

- A returned post is an advertised listing, not a completed transaction.
- A displayed price is an asking price.
- Result order is based on last modification, not demand ranking.
- Repeated listings, reposts, variants, and stale posts must be handled before counts are used as competition or supply indicators.
- No demand, sales volume, margin, or market share may be inferred from listing counts alone.

## Current status

- Official API route, authentication header, and `SEARCH_POST` permission identified from the Divar-maintained SDK.
- Request model inspected; no documented free-text keyword property.
- Credential not yet supplied/configured.
- Intended category coverage for general merchandise still needs confirmation.
- No Divar request has been made by this project.
- No workflow has been created or run for Divar.
- Production collector remains disabled.
