# Divar Access Review

## Decision

Use the official Divar Kenar Open Platform Finder API as the only candidate integration path for the first Divar probe. Do not use undocumented website endpoints or browser-session scraping.

## Official interface evidence

The Divar-maintained Python SDK documents:

- API host: `https://open-api.divar.ir`
- Search operation: `POST /v2/open-platform/finder/post`
- Required API-key permission: `SEARCH_POST`
- API-key header name: `X-API-Key`
- Response: published classified posts; the SDK documentation says results are ordered by last modification.

References:

- Official SDK repository: https://github.com/divar-ir/kenar-sdk-python
- Finder API documentation: https://github.com/divar-ir/kenar-sdk-python/blob/main/docs/FinderApi.md
- Kenar developer portal / registration entry point: https://divar.ir/

The official SDK is the source of truth for the endpoint and authentication contract. Third-party copies and undocumented internal website endpoints are not used to define this integration.

## Credential prerequisite

Before any request can be made, the user must:

1. Register/sign in to the Divar Kenar developer panel.
2. Create an application.
3. Create an API key for that application.
4. Ensure the application key has only the `SEARCH_POST` permission.

The API key must be stored as a GitHub Actions repository secret named `DIVAR_API_KEY` (or supplied through another approved secret manager). It must never be written to a source file, workflow output, log, commit, or issue. Do not send the key in chat.

## Probe boundary (not yet implemented or run)

After the credential prerequisite is met and the user explicitly approves a separate run, prepare a manual-only, read-only probe with:

- One search POST request to the documented Finder endpoint.
- One small, fixed query/city/category payload whose exact schema is validated against the official SDK model before use.
- A short request timeout and strict response-size cap.
- No pagination in the first probe.
- No retries, proxy rotation, cookies, browser impersonation, or access-control bypass.
- Redacted diagnostics only; never print request headers or secrets.
- No persistent listing data in the first probe.
- No schedule, cron, push trigger, or production collector.

The exact request body must be derived from the official `FinderSearchPostsV2Request` model. Do not guess its fields or substitute an undocumented website-search payload.

## Evidence interpretation

- A returned post is an advertised listing, not a completed transaction.
- A displayed price is an asking price.
- The API documentation says results are ordered by last modification; result order is not a demand ranking.
- Repeated listings, reposts, variants, and stale posts must be handled before counts are used as competition or supply indicators.
- No demand, sales volume, margin, or market share may be inferred from listing counts alone.

## Current status

- Official API route and required permission identified from the Divar-maintained SDK.
- Credential not yet supplied/configured.
- Request schema still needs exact model inspection before implementing the probe.
- No Divar request has been made by this project.
- No workflow has been created or run for Divar.
- Production collector remains disabled.
