# Work Packages

Each work package (WP) is a unit one agent (or one human) completes alone. **Write sets are exclusive:** no path appears in two WPs. Anything not in your write set is read-only to you (AGENTS §2). Paths ending in `/` mean the whole folder.

Legend: **Lane** = role from DESIGN §14.1. **Deps** = WPs that must be `done` (merged) before you start, unless marked *(stub ok)*, meaning you can start against WP-00's stubs.

---

## 0. Ownership rules that apply to every WP

1. **Stub hand-over.** WP-00 creates every stage module as a stub that satisfies the contract and returns valid dummy output. When a stage WP claims its module, ownership of that file passes to that WP. WP-00 never touches it again except through a change request.
2. **Tests.** Each WP owns `tests/<area>/` as listed. Shared fixtures live in `tests/fixtures/<area>/` (owned by the same WP). `tests/conftest.py` and `tests/fixtures/common/` belong to WP-00.
3. **`__init__.py` files** belong to the WP that owns the folder.
4. **Generated outputs** (`results/…`, `packs/*/build/`, `models/…`) belong to the WP whose script generates them.
5. **No new top-level folder** without an Integrator change request.

---

## 1. Lane: Integration

### WP-00: Foundation and Integrator  *(blocks all code WPs)*

| Field | Value |
|---|---|
| Lane | Integration (owner or a designated agent) |
| Deps | none |
| Writes | `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `.gitignore`, `.gitattributes`, `.githooks/`, `.github/`, `farhang/__init__.py`, `farhang/types.py`, `farhang/pipeline.py`, `farhang/ingest.py`, `farhang/config.py`, `farhang/log.py`, `farhang/errors.py`, `config/schemas/`, `tests/conftest.py`, `tests/fixtures/common/`, `tests/pipeline/`, `tests/architecture/`, `docs/`, `AGENTS.md`, `CLAUDE.md`, `.agents/README.md`, and **initial stubs** of every stage module (hand-over rule) |
| Traces | ADR-0001, ADR-0002, ADR-0018, ADR-0019, ADR-0020 |
| Delivers | `types.py` transcribed exactly from `data-contracts.md` (`CONTRACT_VERSION="1.0"`); a stub for each stage returning valid dummy outputs; a `Pipeline` that runs end to end on stubs; `load_config` + JSON schemas for `config/*.yaml`; logging filter (ADR-0012); `errors.py` hierarchy; architecture import test; `.gitignore` covering `state/`, `data/human/raw/`, `models/**/*.bin` etc.; hooks wired (`git config core.hooksPath .githooks`, run by the owner) |
| Acceptance | `python -c "from farhang.pipeline import Pipeline"` works. `pytest tests/pipeline tests/architecture` green with stubs. `mypy --strict farhang/types.py` passes. Invariants I-1…I-10 asserted in `tests/pipeline/test_invariants.py` |
| Ongoing | Applies change requests, merges WPs in dependency order, keeps `main` green |

---

## 2. Lane: Engine

### WP-E1: Tokenizer
| Writes | `farhang/tokenizer.py`, `tests/tokenizer/`, `tests/fixtures/tokenizer/` |
|---|---|
| Deps | WP-00 |
| Traces | FR-02, ADR-0002, R-10, UC-01 |
| Delivers | `tokenize()`, `tokenize_plain()`, `TOKENIZER_VERSION`. Atomic: placeholders, URLs, emails, `#tags`, `@mentions`, numbers with units/k/commas (`5k`, `500rs`, `1,500`), emoji sequences (ZWJ), Arabic-script runs; offsets mapped via `offset_map`; `kind` set |
| Acceptance | ≥ 40 table-driven cases incl. emoji ZWJ, `a/c`, `03xx` already masked, mixed script. I-10 holds. 1,000-msg fuzz without exception. < 0.3 ms per 200-char message |

### WP-E2: Privacy masking
| Writes | `farhang/privacy.py`, `tests/privacy/`, `tests/fixtures/privacy/` |
|---|---|
| Deps | WP-00 |
| Traces | UC-02, FR-03–05, NFR-03, BR-10, ADR-0012, R-20–22 |
| Delivers | `mask()`, `PRIVACY_VERSION`, detectors in fixed order, Luhn, placeholder numbering, escape of user-typed placeholders, fail-closed `PrivacyError` |
| Acceptance | All AT-02.x. `test_no_leak.py` written here as an end-to-end test (runs against stubs first; the integrator re-runs it at every merge) |

### WP-E3: LID rule layer
| Writes | `farhang/lid/rules.py`, `tests/lid/rules/` |
|---|---|
| Deps | WP-00, WP-E1 *(stub ok)* |
| Traces | FR-07, ADR-0004, R-12 |
| Delivers | `rule_tag()`: number, amount, url, hashtag, mention, laughter (pack-configurable patterns), emoji, placeholder, punct, `script_arabic` (UR), `LID_OVERRIDE` lookup via `pack.graph.lid_override` |
| Acceptance | Every `TokenKind` covered. Laughter variants (`hahahaha`, `hehe`, `lol`, `lmao`, `xD`) tagged. Words never rule-tagged unless overridden |

### WP-E4: LID tagger (CRF, optional encoder)
| Writes | `farhang/lid/__init__.py`, `farhang/lid/crf.py`, `farhang/lid/encoder.py`, `scripts/train_lid.py`, `models/lid/`, `tests/lid/tagger/` |
|---|---|
| Deps | WP-E1, WP-E3, WP-D5 (LID labels), WP-K1 (seed lexicon) *(start features on fixtures)* |
| Traces | FR-06, FR-08, UC-17, ADR-0005 |
| Delivers | `tag()` = rules then CRF. Trainer with fixed seed + model card. Encoder path behind `pack.yaml: lid.model` (Should) |
| Acceptance | Dev macro-F1 reported in model card. `tag()` < 5 ms for 30 tokens. Deterministic training |

### WP-E5: Normalisation
| Writes | `farhang/normalise/` (`__init__.py`, `phonetic.py`, `variants.py`, `cluster.py`), `tests/normalise/` |
|---|---|
| Deps | WP-G1 *(stub ok)*, WP-E6 *(stub ok)* |
| Traces | FR-09–12, ADR-0003, R-11, R-15, R-17, knowledge-graph §4–5 |
| Delivers | `phonetic_key()` per §6.2.1 driven by `PhoneticRules`; `score_pair()`; `candidates()`; `normalise()` with lookup/inference/unknown_variant; EN lower + slang; homograph guard; `cluster.py` algorithms used by `build_graph.py` (connected components + split) |
| Acceptance | "kiya"→"ky", "pesay"→"ps", "bhaiiii"→"bhaii" first step. AT-01.7. Homograph never inferred. Chaining test kar/kare/kari stays split with fixture weights |

### WP-E6: Pack loader, schema and template
| Writes | `farhang/packs.py`, `packs/_schema/`, `packs/_template/`, `tests/packs/`, `tests/fixtures/packs/` |
|---|---|
| Deps | WP-00 |
| Traces | FR-30, FR-31, FR-33, UC-09, UC-18, ADR-0008 |
| Delivers | `load_pack`, `load_all`, `validate` (all errors, `file:line: field: problem`), CLI `python -m farhang.packs validate <id>`, fixture pack `xx-mini`, `test_no_pack_branches.py` |
| Acceptance | AT-09.1–09.3, AT-18.2. Load of `xx-mini` < 200 ms |

### WP-E7: Entities, amounts and dates
| Writes | `farhang/entities.py`, `tests/entities/` |
|---|---|
| Deps | WP-E6 *(stub ok)* |
| Traces | FR-13, FR-14, BR-07–09, R-18 |
| Delivers | Gazetteer exact + char-n-gram fuzzy (threshold from pack), multi-token aliases ("habib bank"), Urdu-script aliases, amounts ("5k", "5 hazar", "paanch sau", "1.5 lakh", "500rs"), relative dates against `now` in Asia/Karachi |
| Acceptance | ≥ 30 cases. Values exact. `hbl`/`HBL`/`habib bank`/`حبیب بینک` → `bank:hbl` with fixture gazetteer |

### WP-E8: Pack tuning script
| Writes | `scripts/tune_pack.py`, `results/tuning/`, `tests/scripts/tune/` |
|---|---|
| Deps | WP-E5, WP-G1, WP-D5 |
| Traces | UC-10, FR-32, R-33 |
| Delivers | Search per ADR/UC-10, write-back into `pack.yaml` **only the `tuned:` block** (pack contents otherwise owned by WP-K*), τ proposal file |
| Acceptance | AT-10.1, AT-10.2 |
| Note | Writing the `tuned:` block of `packs/<id>/pack.yaml` is the one sanctioned cross-write. The K-WP keeps ownership of everything else in the file |

### WP-G1: Graph store, queries and build script
| Writes | `farhang/graph/` (`__init__.py`, `store.py`, `queries.py`), `scripts/build_graph.py`, `packs/*/build/` (generated), `tests/graph/` |
|---|---|
| Deps | WP-00; uses `normalise/cluster.py` from WP-E5 *(stub ok)* |
| Traces | DESIGN §6, knowledge-graph.md, ADR-0006, ADR-0017 (in-memory apply), BR-11, BR-12 |
| Delivers | `GraphStore` impl, `graph.json` read/write (canonical JSON), overlay replay, precedence, `explain_surface`, `path_for`, build report |
| Acceptance | AT-07.1/07.2. Load 50k-surface synthetic graph < 2 s. Precedence tests |

---

## 3. Lane: Models

### WP-M1: Shared concepts, intents and router config
| Writes | `config/concepts.yaml`, `config/intents/`, `config/router.yaml`, `tests/config/` |
|---|---|
| Deps | WP-00 (schemas) |
| Traces | domain-model §4–5, BR-01–06, ADR-0007, ADR-0020 |
| Delivers | Concept inventory, fraud/high sets, 15 intents with signatures, default urgency, action templates, `combine.alpha` default 0.6, `tau` default 0.80, `target_precision` 0.95, `max_payload_chars` 1500 |
| Acceptance | Validates against `config/schemas/`. Every intent in DESIGN §8.1 present. After release, `config/concepts.yaml` becomes Integrator-owned |

### WP-M2: Concept extraction
| Writes | `farhang/concepts.py`, `tests/concepts/` |
|---|---|
| Deps | WP-G1 *(stub ok)*, WP-M1 |
| Traces | FR-15, R-16 |
| Delivers | Longest-first phrase matching over normalised tokens (allow one gap token for particles like "ho/hai" configured in pack), single-word `EXPRESSES`, token index tracking, no double counting |
| Acceptance | "kat gaye" beats "kat". "mila nahi" and "nahi mila" both → NOT_RECEIVED (via phrases). < 1 ms |

### WP-M3: Intent classifier and training
| Writes | `farhang/intent/classifier.py`, `scripts/train_intent.py`, `models/intent/`, `results/learning_curve.json`, `tests/intent/classifier/` |
|---|---|
| Deps | WP-D3 (training data), WP-D7 (splits), pipeline running on real E-stages for normalised text (can start on stubs + fixtures) |
| Traces | FR-16, UC-17, DESIGN §8.5, R-01 |
| Delivers | Embedding + concept-indicator LR, TF-IDF fallback, model card, learning curve, leakage-guarded data loading via `data/loaders.py` |
| Acceptance | AT-17.1, AT-17.2. Inference < 15 ms CPU |

### WP-M4: Intent rules, combination, calibration, urgency
| Writes | `farhang/intent/__init__.py`, `farhang/intent/rules.py`, `farhang/intent/calibrate.py`, `tests/intent/rules/`, `tests/intent/test_urgency_property.py` |
|---|---|
| Deps | WP-M1, WP-M3 *(stub ok)* |
| Traces | FR-17, FR-18, ADR-0009, ADR-0010, BR-02, BR-03, UC-03 |
| Delivers | `rule_scores()`, `urgency()`, `predict()` combining per ADR-0009, temperature fit/apply, τ proposal |
| Acceptance | AT-03.5, AT-17.3, zero-concept fallback, I-8 |

### WP-M5: Router
| Writes | `farhang/router.py`, `tests/router/` |
|---|---|
| Deps | WP-M1 |
| Traces | FR-19–22, BR-01, BR-04–06, UC-03, UC-04, ADR-0011 |
| Delivers | `route()` with urgency-first precedence, template slot filling from entities, LLM payload builder with truncation |
| Acceptance | AT-03.1–03.4, AT-04.1–04.4, I-5, I-6 |

### WP-M6: Learning loop
| Writes | `farhang/learning.py`, `tests/learning/` |
|---|---|
| Deps | WP-G1 |
| Traces | UC-06, FR-27–29, ADR-0017, NFR-22, BR-11, BR-12 |
| Delivers | `ReviewQueue`, `apply_feedback()`, file locking (`portalocker` or `msvcrt`/`fcntl` shim; dependency needs owner approval), labels append |
| Acceptance | AT-06.1–06.5 |

### WP-M7: Insights
| Writes | `farhang/insights.py`, `scripts/seed_insights.py`, `tests/insights/` |
|---|---|
| Deps | WP-00 |
| Traces | UC-15, FR-43 |
| Delivers | `ResultSink` JSONL impl (no text), `aggregate()`, replay seeding from train/dev only |
| Acceptance | AT-15.1, AT-15.2 |

---

## 4. Lane: Data

### WP-D1: Annotation guidelines  *(start immediately; no code deps)*
| Writes | `data/guidelines.md` |
|---|---|
| Deps | none |
| Traces | DESIGN §7.4, R-03 |
| Delivers | UR/EN/OTH/IGN policy, hard cases with ≥ 30 worked examples, intent tie-break list, urgency rules for annotators, writer instructions (no real PII, own style, no copying) |
| Acceptance | Owner sign-off **before** any labelling |

### WP-D2: Urdish human message collection and labelling
| Writes | `data/human/ur/`, `data/human/raw/` (git-ignored), `data/forms/`, `data/clean.py`, `data/annotate.py`, `tests/data/human/` |
|---|---|
| Deps | WP-D1, WP-E1 + WP-E2 for token-level gold (can collect before) |
| Traces | UC-16, FR-44 |
| Delivers | 300–500 messages, intents, urgency, token LID gold, 20% double annotation |
| Acceptance | AT-16.1. Counts by intent and writer reported in handoff |

### WP-D3: Synthetic and noise data (training only)
| Writes | `data/generate_synthetic.py`, `data/noise.py`, `data/synthetic/`, `tests/data/synthetic/` |
|---|---|
| Deps | WP-M1 (intent descriptions); paid API use needs owner approval |
| Traces | DESIGN §8.2, R-04 |
| Delivers | Labelled `source:"synthetic"` / `"noise"`, deduplicated, diverse prompts recorded |
| Acceptance | No record without `source`. Zero overlap with `data/human/*` test writers' text (exact + Jaccard ≥ 0.9) |

### WP-D4: Data preparation and validation
| Writes | `data/lid/`, `data/LICENSES.md` |
|---|---|
| Deps | none |
| Traces | DESIGN §8.2 |
| Delivers | Cleaned and split LID training data, SHA-256 of datasets, source documentation |
| Acceptance | Splits verified. No test-set leakage into training |

### WP-D5: Tuning sets (variant pairs, LID token labels)
| Writes | `packs/ur-roman-en/variant_dev.tsv`, `packs/ur-roman-en/lid_train/`, `packs/hi-roman-en/variant_dev.tsv`, `tests/data/tuning/` |
|---|---|
| Deps | WP-D1, WP-E1 |
| Traces | DESIGN §8.3 |
| Delivers | 300 Urdish pairs with hard negatives; 150–300 token-labelled sentences (not from test writers) |
| Acceptance | Format validated by WP-E6 validator |

### WP-D6: Hinglish human test messages
| Writes | `data/human/hi/`, `tests/data/hinglish/` |
|---|---|
| Deps | WP-D1 |
| Traces | DESIGN §9.6, R-07 |
| Delivers | 100–200 human-written Hinglish banking messages with intent + urgency, labelled "Hindi-English" |
| Acceptance | `source:"human"`, writer ids, never used for training |

### WP-D7: Splits and leakage control
| Writes | `data/splits.py`, `data/splits/`, `data/loaders.py`, `tests/data/test_splits.py`, `tests/data/test_loader_guard.py` |
|---|---|
| Deps | WP-D2 |
| Traces | DESIGN §8.4, R-05, FR-45 |
| Delivers | Writer/template splits, dedupe, near-dup flags, `loaders.py` raising `LeakageError` |
| Acceptance | AT-16.2, AT-17.1 |

---

## 5. Lane: Packs (content)

### WP-K1: `ur-roman-en` pack content
| Writes | `packs/ur-roman-en/` **except** `variant_dev.tsv`, `lid_train/` (WP-D5), `build/` (WP-G1), and the `tuned:` block of `pack.yaml` (WP-E8) |
|---|---|
| Deps | WP-E6 (template + schema), WP-M1 (concept ids) |
| Delivers | `pack.yaml`, `seed_lexicon.tsv` (≥ 300 rows), `homographs.txt`, `phrases.tsv`, `gazetteer.tsv` (PK banks, wallets, telcos, cities), `numbers.yaml`, `README.md` |
| Acceptance | Validator passes. Fraud phrases two-person checked. No benchmark text copied |

### WP-K2: `hi-roman-en` pack content
| Writes | `packs/hi-roman-en/` with the same exceptions as K1 |
|---|---|
| Deps | WP-E6, WP-M1, WP-D4 |
| Delivers | As K1, Hinglish; LID training from COMI-LINGUA data via `scripts/train_lid.py --pack hi-roman-en` (run by K2, artifact under `models/lid/hi-roman-en/`, which is the one sanctioned write into `models/` outside WP-E4, by agreement recorded in handoff) |
| Acceptance | **`git diff --stat main -- farhang/` empty.** Validator passes. Build time recorded for the deck |

### WP-K3: `pa-roman-en` (stretch, cut first)
| Writes | `packs/pa-roman-en/` |
|---|---|
| Deps | WP-E6, WP-M1 |
| Delivers | Seed lexicon + tiny test only |

---

## 6. Lane: Evaluation

### WP-V1: Benchmark builder and freeze
| Writes | `benchmark/build_benchmark.py`, `benchmark/v1/`, `benchmark/v1-hi/`, `tests/benchmark/build/` |
|---|---|
| Deps | WP-E1, WP-E2, WP-D2, WP-D7 (WP-D6 for v1-hi) |
| Traces | UC-11, ADR-0013 |
| Acceptance | AT-11.1–11.3. Owner approves freeze and tags |

### WP-V2: Referee
| Writes | `benchmark/referee.py`, `tests/benchmark/referee/`, `tests/benchmark/test_stdlib_only.py` |
|---|---|
| Deps | none (format defined in UC-12); can start immediately |
| Traces | UC-12, FR-34–37, NFR-06, NFR-08 |
| Acceptance | AT-12.1–12.5 |

### WP-V3: Probe and fair baseline runner
| Writes | `benchmark/prompt.py`, `benchmark/probe.py`, `benchmark/run_llm.py`, `results/probe.json`, `results/predictions/llm-*.jsonl`, `results/metrics/llm-*.jsonl`, `tests/benchmark/runner/` |
|---|---|
| Deps | WP-V1 (for real runs; mock-server tests can start immediately). **Owner budget approval** for live calls |
| Traces | UC-13, ADR-0014 |
| Acceptance | AT-13.1–13.5 |

### WP-V4: Farhang predictions, analysis, latency
| Writes | `benchmark/predict_farhang.py`, `benchmark/analyse.py`, `scripts/bench_latency.py`, `results/scores.json`, `results/scores.md`, `results/critical_misses.md`, `results/figures/`, `results/predictions/farhang*.jsonl`, `results/metrics/latency.jsonl`, `tests/benchmark/analyse/` |
|---|---|
| Deps | WP-V1, WP-V2, integrated pipeline on `main` |
| Traces | DESIGN §9.3, §9.7, NFR-01, H1–H5 |
| Acceptance | Referee reproduces `scores.json` byte-identically from committed predictions. H1–H5 each stated with result |

---

## 7. Lane: Product

### WP-P1: API
| Writes | `api/`, `tests/api/` |
|---|---|
| Deps | WP-00 *(stubs ok)* |
| Traces | api-specification.md, UC-01, UC-06, UC-07, UC-14, UC-18 |
| Delivers | `api/main.py` (startup per RS-5), `api/schemas.py`, `api/routes/*.py`, error mapping, static mount of `web/` |
| Acceptance | All endpoints contract-tested against the spec with stubs. AT-01.3–01.5, AT-18.1, NFR-21 robustness |

### WP-P2: Web UI
| Writes | `web/`, `tests/web/` |
|---|---|
| Deps | WP-P1 *(stub responses ok; use `tests/fixtures/common/understand_golden.json`)* |
| Traces | UC-05, UC-08, UC-14, UC-15, UC-06 (Review UI), DESIGN §11, ADR-0015, R-58, R-59 |
| Acceptance | AT-05.x, AT-14.1, mobile width, keyboard, contrast checklist |

### WP-P3: Container and deployment
| Writes | `Dockerfile`, `.dockerignore`, `scripts/fetch_models.py`, `deploy/` |
|---|---|
| Deps | WP-P1, WP-P2 |
| Traces | ADR-0016, NFR-11–13 |
| Acceptance | `docker build` + run serves UI and `/health`. Public URL checked from a phone (timestamp in handoff). Deploy requires the owner's explicit yes |

### WP-P4: README, deck, video script
| Writes | `README.md`, `presentation/` |
|---|---|
| Deps | WP-V4 for numbers |
| Traces | DESIGN §3, §15, §16, §17, NFR-20 |
| Acceptance | Every number cross-checked against `results/scores.json` (list in handoff). Disclosures complete. Limitations section present. Owner sign-off |

### WP-P5: Showcase frontend (Astro, hosted)
| Writes | `frontend/` |
|---|---|
| Deps | WP-P1 (live mode); replay works without it |
| Traces | UC-05, UC-06, UC-07, UC-08, UC-14, UC-15, DESIGN §11, ADR-0022, R-07, R-58, R-59, NFR-18 |
| Delivers | Landing page with stippled Three.js hero and scroll-driven pipeline; console with Live, Packs, Benchmark, Insights & Review; Vercel deploy |
| Acceptance | `npm run build` passes. All 8 UC-05 sections render from a real response. Replay is labelled and read-only. Benchmark shows the empty state on 404. No horizontal scroll at 360 px. Deploy only with the owner's yes |

---

## 8. Dependency waves (what can run in parallel)

| Wave | Start condition | WPs that can run **simultaneously** |
|---|---|---|
| 0 | now | **WP-00**, WP-D1, WP-D4, WP-V2 |
| 1 | WP-00 merged | WP-E1, WP-E2, WP-E3, WP-E6, WP-G1, WP-M1, WP-M7, WP-P1, WP-P2, WP-V3 (mock only), WP-D2 (collection) |
| 2 | Wave-1 deps merged as listed | WP-E5, WP-E7, WP-K1, WP-M2, WP-M4, WP-M5, WP-M6, WP-D3, WP-D5, WP-D6, WP-D7 |
| 3 | data + stages merged | WP-E4, WP-M3, WP-V1 (**freeze before any model tuning**), WP-K2 |
| 4 | benchmark frozen + models | WP-E8, WP-V3 (live, owner-approved), WP-V4, WP-P3 |
| 5 | numbers exist | WP-P4, WP-K3 (if time) |

Mapping to the DESIGN §14.2 timeline: waves 0–1 ≈ Fri 23:30–01:30; wave 2 ≈ 01:30–05:00; wave 3 ≈ 09:00–13:00; wave 4 ≈ 13:00–16:00; wave 5 ≈ 16:00–19:00 (feature freeze).

## 9. Path → owner index (for quick lookup)

| Path | Owner |
|---|---|
| `farhang/types.py`, `pipeline.py`, `ingest.py`, `config.py`, `log.py`, `errors.py`, `__init__.py` | WP-00 |
| `farhang/tokenizer.py` | WP-E1 |
| `farhang/privacy.py` | WP-E2 |
| `farhang/lid/rules.py` | WP-E3 |
| `farhang/lid/__init__.py`, `crf.py`, `encoder.py` | WP-E4 |
| `farhang/normalise/**` | WP-E5 |
| `farhang/packs.py` | WP-E6 |
| `farhang/entities.py` | WP-E7 |
| `farhang/graph/**` | WP-G1 |
| `farhang/concepts.py` | WP-M2 |
| `farhang/intent/classifier.py` | WP-M3 |
| `farhang/intent/__init__.py`, `rules.py`, `calibrate.py` | WP-M4 |
| `farhang/router.py` | WP-M5 |
| `farhang/learning.py` | WP-M6 |
| `farhang/insights.py` | WP-M7 |
| `config/concepts.yaml` | WP-M1, then WP-00 after M1 release |
| `config/intents/**`, `config/router.yaml` | WP-M1 (τ/α updates via change request with proposal files) |
| `config/schemas/**` | WP-00 |
| `packs/_schema/**`, `packs/_template/**` | WP-E6 |
| `packs/ur-roman-en/**` | WP-K1 (exceptions: D5, G1, E8 as listed) |
| `packs/hi-roman-en/**` | WP-K2 (same exceptions) |
| `packs/pa-roman-en/**` | WP-K3 |
| `api/**` | WP-P1 |
| `web/**` | WP-P2 |
| `frontend/**` | WP-P5 |
| `Dockerfile`, `.dockerignore`, `deploy/**` | WP-P3 |
| `README.md`, `presentation/**` | WP-P4 |
| `data/guidelines.md` | WP-D1 |
| `data/human/ur/**`, `data/human/raw/**`, `data/forms/**`, `data/clean.py`, `data/annotate.py` | WP-D2 |
| `data/generate_synthetic.py`, `data/noise.py`, `data/synthetic/**` | WP-D3 |
| `data/lid/**`, `data/LICENSES.md` | WP-D4 |
| `data/human/hi/**` | WP-D6 |
| `data/splits.py`, `data/splits/**`, `data/loaders.py` | WP-D7 |
| `benchmark/build_benchmark.py`, `benchmark/v1/**`, `benchmark/v1-hi/**` | WP-V1 |
| `benchmark/referee.py` | WP-V2 |
| `benchmark/prompt.py`, `probe.py`, `run_llm.py` | WP-V3 |
| `benchmark/predict_farhang.py`, `analyse.py` | WP-V4 |
| `scripts/build_graph.py` | WP-G1 |
| `scripts/tune_pack.py` | WP-E8 |
| `scripts/train_lid.py` | WP-E4 |
| `scripts/train_intent.py` | WP-M3 |
| `scripts/seed_insights.py` | WP-M7 |
| `scripts/bench_latency.py` | WP-V4 |
| `scripts/fetch_models.py` | WP-P3 |
| `models/lid/**` | WP-E4 (K2 writes `models/lid/hi-roman-en/` by recorded agreement) |
| `models/intent/**` | WP-M3 |
| `results/probe.json`, `results/predictions/llm-*`, `results/metrics/llm-*` | WP-V3 |
| `results/tuning/**` | WP-E8 (M3/M4 may write `tau-proposal.json`, `alpha-proposal.json` only) |
| `results/learning_curve.json` | WP-M3 |
| all other `results/**` | WP-V4 |
| `state/**` | runtime only (no agent commits) |
| `.agents/claims/<WP>.md`, `.agents/handoffs/<WP>.md` | that WP |
| `.agents/requests/*` | the requesting WP creates; the owning WP appends a `resolution:` |
| `docs/**`, `AGENTS.md`, `CLAUDE.md`, `.githooks/**`, `.gitignore`, `pyproject.toml`, `requirements*.txt` | WP-00 |
| `CONTRACT.md` in any folder | WP-00 |
