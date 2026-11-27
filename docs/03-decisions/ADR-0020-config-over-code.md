# ADR-0020: Configuration over Code; `config/`, `state/`, `models/` Folders

**Status:** Accepted. **Extends** the DESIGN §13 layout.

**Context.** τ, templates and weights must be configuration (DESIGN §5.2 [7]). After the freeze, only config fixes are allowed (DESIGN §4).

**Decision.** Add top-level folders not in the DESIGN §13 tree:

| Folder | Holds | Git |
|---|---|---|
| `config/` | `concepts.yaml`, `intents/banking.yaml` (signatures, default urgency, templates, `combine.alpha`), `router.yaml` (τ, target precision, max payload chars, prompt id), `schemas/` | committed |
| `models/` | trained artifacts + model cards | small files committed; > 5 MB fetched at build |
| `state/` | overlays, labels, insights (runtime, append-only) | ignored |
| `presentation/` | deck, video script, demo samples | committed |
| `.agents/` | claims, handoffs, change requests | committed |
| `.githooks/` | commit-msg hook | committed |
| `docs/` | this documentation | committed |

Also inside existing folders: `packs/_schema/`, `packs/_template/`, `farhang/ingest.py`, `farhang/config.py`, `farhang/log.py`, `farhang/types.py`.

Thresholds, templates, weights and α are never Python literals (R-26). `load_config` validates every config file at startup.

**Consequences.**
- \+ Post-freeze tuning is a config edit.
- − More files to validate.
