# Architecture Overview

Diagram: [`../diagrams/farhang-architecture.excalidraw`](../diagrams/farhang-architecture.excalidraw) (PNG export next to it). The text below is authoritative. The diagram only illustrates it.

## 1. Architectural style

| Aspect | Choice | ADR |
|---|---|---|
| Overall | **Modular monolith**: one Python package, one process, one container | ADR-0001 |
| Request processing | **Pipes and filters**: ordered pure-function stages with typed I/O | ADR-0001, ADR-0003 |
| Knowledge | **Layered graph**: Surface → Canonical (pack-owned) → Concept → Intent (shared) | ADR-0007 |
| Extensibility | **Data-driven plug-in**: language packs are data + config, no code | ADR-0008 |
| Decision logic | **Hybrid**: deterministic rules where deterministic, models elsewhere, config for thresholds | ADR-0004, ADR-0009, ADR-0020 |
| Evaluation | **Independent referee**: stdlib-only, digest-locked, separate from product code | ADR-0013 |

## 2. System context (level 1)

| External element | Interaction with Farhang | Direction |
|---|---|---|
| Client Application (bank bot) | `POST /v1/understand`, `POST /v1/feedback` | in |
| Demo User / Reviewer (browser) | Web UI served by the same process | in |
| External LLM gateway | **Not called by the product.** Called only by `benchmark/run_llm.py` and `benchmark/probe.py` | out (benchmark only) |
| Public LID dataset (COMI-LINGUA, CC BY-SA 4.0) | Token-level LID training data for the Hinglish pack | in (offline) |
| Hosting platform (HF Spaces / Render) | Runs the container | n/a |

## 3. Containers (level 2)

| Container | Tech | Responsibility | Folder |
|---|---|---|---|
| API service | FastAPI + Uvicorn | HTTP endpoints, validation, static UI hosting | `api/` |
| Core library | Python 3.11 package | Pipeline stages, graph, packs, learning, insights | `farhang/` |
| Web UI | Static HTML + vanilla JS + Cytoscape.js + Vega-Lite (CDN, pinned) | Live/Packs/Benchmark/Insights tabs | `web/` |
| Config | YAML | Concepts, intents, signatures, router τ, templates | `config/` |
| Language packs | TSV/YAML/JSON | Per-language lexicons, phonetics, gazetteers, built graphs | `packs/` |
| Models | Pickle / safetensors + model cards | LID tagger, intent classifier, calibration | `models/` |
| Runtime state | JSONL (append-only) | Overlays, labels, review queue snapshot, insights records | `state/` (git-ignored) |
| Offline tooling | Python scripts | Build graph, tune, train, latency bench | `scripts/` |
| Data tooling | Python scripts + JSONL | Collection, cleaning, synthetic, noise, splits | `data/` |
| Measurement | Stdlib-only Python | Benchmark build, referee, baseline runner, analysis | `benchmark/` |
| Results | JSON/MD/JSONL | Scores, telemetry, figures (all generated) | `results/` |

## 4. Components of the core library (level 3)

| Component | Module | Depends on | Provides |
|---|---|---|---|
| Types | `farhang/types.py` | pydantic | All data contracts |
| Ingest | `farhang/ingest.py` | types | NFC + offset map |
| Privacy | `farhang/privacy.py` | types | `mask()` |
| Tokenizer | `farhang/tokenizer.py` | types | `tokenize()` |
| LID | `farhang/lid/` (`rules.py`, `crf.py`, `encoder.py`, `__init__.py`) | types, packs | `tag()` |
| Normaliser | `farhang/normalise/` (`phonetic.py`, `variants.py`, `cluster.py`, `__init__.py`) | types, graph, packs | `normalise()`, `phonetic_key()` |
| Entities | `farhang/entities.py` | types, packs | `resolve()` |
| Concepts | `farhang/concepts.py` | types, graph, config | `extract()` |
| Intent | `farhang/intent/` (`classifier.py`, `rules.py`, `calibrate.py`, `__init__.py`) | types, config, models | `predict()` |
| Router | `farhang/router.py` | types, config | `route()` |
| Graph | `farhang/graph/` (`store.py`, `queries.py`) | types | `GraphStore`, query functions |
| Packs | `farhang/packs.py` | types, graph | `load_pack()`, `load_all()`, `validate()` |
| Config | `farhang/config.py` | types | `load_config()` |
| Learning | `farhang/learning.py` | types, graph, packs | `ReviewQueue`, `apply_feedback()` |
| Insights | `farhang/insights.py` | types | `record()`, `aggregate()` |
| Pipeline | `farhang/pipeline.py` | all stages | `Pipeline.understand()` |

## 5. Dependency rules (enforced by `tests/architecture/test_imports.py`)

1. `farhang/types.py` imports nothing from `farhang`.
2. Stage modules (`privacy`, `tokenizer`, `lid`, `normalise`, `entities`, `concepts`, `intent`, `router`) import only `types`, `graph`, `packs` and `config`. They **never import each other**. Composition happens only in `pipeline.py`.
3. `farhang/` never imports `api/`, `web/`, `benchmark/`, `scripts/` or `data/`.
4. `benchmark/` never imports `farhang/` **except** `benchmark/predict_farhang.py` (which runs our system to produce predictions) and `benchmark/build_benchmark.py` (which uses the tokenizer and privacy). `referee.py`, `run_llm.py`, `probe.py` and `analyse.py` import only the stdlib.
5. `api/` imports `farhang.pipeline`, `farhang.types`, `farhang.learning`, `farhang.insights` and `farhang.graph.queries`. It holds no linguistic logic.
6. `web/` talks to the API over HTTP only.
7. No module reads `state/` or `models/` except through `farhang/config.py` paths injected at startup.

## 6. Pipeline order (authoritative)

| # | Stage | Function | Input | Output |
|---|---|---|---|---|
| 0 | Ingest | `ingest.prepare(text)` | raw str | `Prepared` (NFC text + offset map) |
| 1 | Privacy | `privacy.mask(prepared)` | `Prepared` | `PrivacyResult` |
| 1b | Tokenize | `tokenizer.tokenize(masked_text, offset_map)` | masked str | `list[Token]` |
| 2 | LID | `lid.tag(tokens, pack)` | tokens | `list[LidTag]` |
| 3 | Normalise | `normalise.normalise(tokens, tags, pack)` | tokens + tags | `list[NormToken]` |
| 4 | Entities | `entities.resolve(norm_tokens, pack, now)` | norm tokens | `list[EntityMatch]` |
| 5 | Concepts | `concepts.extract(norm_tokens, pack, cfg)` | norm tokens | `list[ConceptHit]` |
| 6 | Intent + urgency | `intent.predict(features, cfg, models)` | `IntentFeatures` | `IntentResult` |
| 7 | Route | `router.route(intent_result, payload_parts, cfg)` | intent + parts | `RouteDecision` |

Why tokenization happens after masking (refines DESIGN §5.1): placeholders must be atomic tokens, and PII regexes need raw spans that the tokenizer would split (hyphens, spaces in phone numbers). Offsets still refer to the original message through the offset map. See ADR-0002.

## 7. Cross-cutting concerns

| Concern | Approach |
|---|---|
| Logging | `farhang/log.py` (Integrator) provides `get_logger()`. Structured JSON lines. Allowed fields: `message_id`, `stage`, `ms`, `pack`, `route`, `error_type`. **Text fields are forbidden.** A logging filter drops any record containing `text`, `masked_text` or `vault` keys |
| Timing | `pipeline.py` wraps each stage with `time.perf_counter_ns()`. Stages never time themselves |
| Errors | Each stage raises its own `FarhangError` subclass (`PrivacyError`, `PackError`, `ModelError` …) with **no user text** in the message. The API maps them to status codes |
| Config | Loaded once at startup into immutable pydantic models. Injected, never global |
| Concurrency | Uvicorn single worker, async endpoints calling sync pipeline in a threadpool. Graph reads are lock-free. Overlay writes take a `threading.Lock` + file lock |
| Versioning | `CONTRACT_VERSION` in `types.py`; `pack.version` per pack; `tokenizer_version` and `privacy_version` constants recorded in the benchmark |
