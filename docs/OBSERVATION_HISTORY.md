# Observation and price history (Phase 2.3)

## Purpose
Build an auditable history from timestamped canonical MarketObservation records. Preserve source evidence, detect meaningful changes, and avoid interpreting a missing search result as proof that a listing disappeared.

## Current implementation
`src/meverd_market_intelligence/observation_history.py` provides pure, deterministic, in-memory functions:

- `build_observation_history(observations)` groups records by source plus source record ID; source URL is the fallback. If both stable references are missing, it uses observation ID and deliberately avoids guessing that separate snapshots are the same listing.
- Every unique observation ID is retained in the observation ledger, including unchanged snapshots. An identical duplicate observation ID is ignored; the same ID with a different payload raises an explicit collision error.
- The derived event stream emits `first_seen`, `price_changed`, `availability_changed`, and `metadata_changed`. Identical consecutive states do not create duplicate change events; the underlying observations remain preserved.
- First-seen and last-seen timestamps, observation count, unchanged snapshot count, current state, source identifiers, source URL, and full serialized observations are returned.
- Observation time, explicit collection time, and explicit source-reported update time are separate fields. Collection/source timestamps are read only from named fields in the collection metadata and must be timezone-aware.
- `classify_presence(...)` returns `present`, `disappeared`, or `unknown`. Absence becomes `disappeared` only when the caller explicitly attests to a complete scan and supplies the same non-empty scan-scope ID as the expected scope. Otherwise absence remains unknown.

## Storage decision
No database, file persistence, scheduler, or background job is introduced in Phase 2.3. The implementation is an in-memory transformation layer only. This avoids choosing a storage engine before its backup/export, durability, and resource footprint are reviewed. The returned structure is JSON-compatible and can later be persisted by an explicitly approved storage adapter.

## Data and safety rules
- Source observations and raw payloads are never modified.
- No inferred price, currency, quantity, availability, or source update time is added.
- Asking prices remain distinct from verified transactions.
- An unchanged snapshot is not deleted; only redundant derived change events are coalesced.
- Missing records in partial search results are not marked disappeared.
- No live requests, seller contact, purchasing, or scheduled collection are part of this module.

## Offline test coverage
The focused suite covers first-seen, price and availability changes, simultaneous changes, unchanged snapshots, stable-key grouping and fallbacks, duplicate IDs and collisions, deterministic ordering, separate timestamp fields, invalid timestamps, and presence/disappearance evidence gates.
