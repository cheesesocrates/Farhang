# Testing Strategy

## 1. Test levels

| Level | Scope | Location | Owner | Runs |
|---|---|---|---|---|
| Unit | One function/module, pure | `tests/<area>/` | Module's WP | every commit |
| Contract | Types, invariants I-1…I-10, signatures vs `data-contracts.md` | `tests/pipeline/test_invariants.py`, `tests/architecture/` | WP-00 | every merge |
| Architecture | Import rules (architecture-overview §5), no pack branches, stdlib-only measurement | `tests/architecture/`, `tests/packs/test_no_pack_branches.py`, `tests/benchmark/test_stdlib_only.py` | WP-00 / E6 / V2 | every merge |
| Golden | End-to-end `understand()` on fixed messages, with expected key fields | `tests/pipeline/test_understand_golden.py` | WP-00 (fixtures from stage WPs via requests) | every merge |
| Privacy leak | Canary values through the whole system | `tests/privacy/test_no_leak.py` | WP-E2 | every merge (**blocking**) |
| API contract | Endpoints vs `api-specification.md` | `tests/api/` | WP-P1 | every merge |
| Property | Urgency precedence, router invariants, tokenizer round trip | `tests/intent/test_urgency_property.py`, `tests/router/`, `tests/tokenizer/` | owners | every merge |
| Determinism | Same input/seed → same output (pipeline, training, benchmark build, referee) | various | owners | every merge |
| Performance | Latency p50/p95, pack load time | `scripts/bench_latency.py`, `tests/graph/test_load_time.py` | WP-V4, WP-G1 | before freeze |
| Measurement | Referee math against hand-computed examples | `tests/benchmark/referee/` | WP-V2 | every merge |
| UI | Rendering from golden fixture; manual checklist | `tests/web/` | WP-P2 | before deploy |

## 2. Test case families (T-xx)

| ID | Family | Example | UC/FR |
|---|---|---|---|
| T-01 | Tokenizer atomicity and offsets | `"5k"`, `<CNIC_1>`, emoji ZWJ, URLs stay one token | FR-02 |
| T-02 | PII detection and fail-closed | canaries, Luhn, overlap, escaping | UC-02 |
| T-03 | No PII leak | canaries absent from every sink | NFR-03 |
| T-04 | LID rules | laughter, placeholders, Arabic script | FR-07 |
| T-05 | LID tagger quality | dev macro-F1 in model card | FR-08 |
| T-06 | Normalisation UR-only | EN tokens never clustered | FR-09, R-11 |
| T-07 | Homograph guard | "main", "se", "par" | FR-12 |
| T-08 | Entity values | 5k → 5000, "paanch sau" → 500 | FR-13–14 |
| T-09 | Phrase longest-first | "kat gaye" over "kat" | FR-15 |
| T-10 | Hybrid intent scoring | zero-concept fallback, α combination | FR-17 |
| T-11 | Urgency precedence | fraud concept forces CRITICAL | FR-18, BR-02 |
| T-12 | Routing invariants | CRITICAL → HUMAN_PRIORITY, payload masked | FR-19–21 |
| T-13 | Learning loop | correct once → next message uses edge | FR-27–29 |
| T-14 | Pack validation | all errors listed, fail-fast startup | FR-30 |
| T-15 | Benchmark integrity | digest mismatch → refuse | FR-34 |
| T-16 | Referee math | macro-F1, bootstrap, McNemar on tiny sets | FR-36 |
| T-17 | Baseline fairness | one correction turn, prompt hash, cap | FR-38 |
| T-18 | Data leakage | test writers blocked in loaders | FR-45 |
| T-19 | API robustness | empty, huge, emoji-only input | NFR-21 |
| T-20 | Hook enforcement | attribution trailers rejected | AGENTS §6 |

## 3. Fixtures

| Fixture | Path | Owner |
|---|---|---|
| Canary PII values | `tests/fixtures/common/canaries.json` | WP-00 |
| Golden understand response | `tests/fixtures/common/understand_golden.json` | WP-00 (updated by request as stages land) |
| Mini pack `xx-mini` | `tests/fixtures/packs/xx-mini/` | WP-E6 |
| Mini benchmark (6 items) | `tests/fixtures/benchmark/` | WP-V2 |
| Mock LLM server | `tests/fixtures/benchmark/mock_llm.py` | WP-V3 |

Fixture text is written by the team for tests. **Never copy benchmark test items into fixtures.**

## 4. Commands

```
python -m pytest -q                          # everything
python -m pytest tests/<area> -q             # your WP
python -m pytest -q -m "not slow"            # fast loop
python -m pytest --cov=farhang --cov-report=term-missing
python benchmark/referee.py --benchmark benchmark/v1 --pred results/predictions/farhang.jsonl --out results/
python scripts/bench_latency.py --pack ur-roman-en
```

Markers: `slow` (training, large graphs), `network` (never runs in CI by default), `manual`.

## 5. Gates

| Gate | Condition |
|---|---|
| Merge to `main` | Full suite green; privacy leak test green; architecture tests green |
| Benchmark freeze | WP-E1 + WP-E2 merged; `TOKENIZER_VERSION`/`PRIVACY_VERSION` fixed |
| Feature freeze (19:00) | All Must FRs have passing acceptance tests or are listed as gaps in README Limitations |
| Submission | DESIGN §15 checklist complete; referee reproduces scores |
