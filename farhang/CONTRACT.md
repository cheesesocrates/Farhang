# CONTRACT: `farhang/` (core library)

## Purpose
The product. Pure-function pipeline stages, graph store, pack loader, learning loop and insights. Imported by `api/`, `scripts/` and `benchmark/predict_farhang.py`.

## Owners (per file; see `docs/05-agents/work-packages.md` §9)
| File / subfolder | WP |
|---|---|
| `__init__.py`, `types.py`, `pipeline.py`, `ingest.py`, `config.py`, `log.py`, `errors.py` | WP-00 |
| `tokenizer.py` | WP-E1 |
| `privacy.py` | WP-E2 |
| `lid/` | WP-E3 (`rules.py`), WP-E4 (rest) |
| `normalise/` | WP-E5 |
| `packs.py` | WP-E6 |
| `entities.py` | WP-E7 |
| `graph/` | WP-G1 |
| `concepts.py` | WP-M2 |
| `intent/` | WP-M3 (`classifier.py`), WP-M4 (rest) |
| `router.py` | WP-M5 |
| `learning.py` | WP-M6 |
| `insights.py` | WP-M7 |

## May contain
Python modules implementing the signatures in `docs/02-architecture/data-contracts.md`, private helpers prefixed `_`, and module-level constants that are **not** tunable (regex patterns, enum maps).

## Must not contain
- Pack-specific branches (`if pack.id == …`) or language-specific word lists (those belong in `packs/`). (R-30)
- Thresholds, weights, τ, α or templates as literals. They come from `config/` or `pack.yaml`. (R-26)
- Network calls of any kind. (ADR-0011)
- File writes, except `learning.py` (overlay/labels) and `insights.py` (records), using paths from `AppConfig.paths`.
- Imports from `api`, `web`, `benchmark`, `scripts`, `data`.
- Training code (it lives in `scripts/`). Inference-time model loading is allowed.
- `print()` statements. Use `farhang.log.get_logger()`.

## Interfaces
- **In:** `AppConfig` (from `config/`), `Pack` objects (from `packs/`), `ModelBundle` (from `models/`).
- **Out:** `Pipeline.understand() → UnderstandResult`, `learning.apply_feedback`, `graph.queries.*`, `insights.aggregate`.

## Invariants
1. Stage modules never import each other. Only `pipeline.py` composes them.
2. Every stage is deterministic given (inputs, pack state, config, models).
3. No raw PII outside `Prepared.original` and `PrivacyResult.vault`, and neither is ever serialised or logged.
4. Contract invariants I-1…I-10 (`data-contracts.md` §6).
5. Exceptions are `FarhangError` subclasses with messages that contain **no user text**.

## How agents touch this folder
- Claim the WP, then edit only your file(s). Stubs created by WP-00 pass to you on claim.
- Need a new field or type → change request to WP-00. Never add it to `types.py` yourself.
- Need another stage's behaviour → depend on its contract, not its internals. Mock it in your tests.

## Done checks
`pytest tests/<your area>` green. `tests/architecture/` green. Docstring on every public function.
