# MEVERD Market Intelligence

A lightweight, evidence-first market intelligence core for Iranian marketplaces.

Initial source targets: Torob, Divar, Digikala, and Basalam. Source adapters remain disabled until their permitted access methods are verified.

## Phase 1: core package

Phase 1 provides:
- A typed, canonical market-observation contract.
- Explicit source, record, evidence, price, and quality types.
- Persian/Arabic digit normalization and conservative title normalization.
- Deterministic provenance, freshness, and evidence-consistency checks.
- JSON Schemas for observations and opportunity candidates.
- Unit-test source code. Tests have not been run yet.

The core has no runtime third-party dependencies and performs no network calls.

## Local setup

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
python -m pip install -e .
```

To run the unit tests locally after installation:

```bash
python -m unittest discover -s tests -v
```

No GitHub Actions workflow is enabled or required for this setup. Do not trigger a workflow without explicit user approval.

## Data integrity rules

- A listing or seller count is not proof of a completed sale or real demand.
- Displayed prices are asking prices unless transaction evidence is verified.
- Keep IRR and IRT distinct; never silently convert Rial and Toman.
- Preserve source references, timestamps, and raw observed values.
- Unknown values remain unknown; they are never replaced with fabricated estimates.
- Do not bypass authentication, CAPTCHAs, rate limits, or other access controls.

## Governance

All collection is read-only. Source adapters, scheduled collection, and external actions remain disabled pending access review and explicit approval. Every workflow run and merge requires the user's explicit approval.

See [PROJECT_STATE.md](PROJECT_STATE.md), [Phase 1 scope](docs/PHASE_1.md), and [architecture](docs/ARCHITECTURE.md).
