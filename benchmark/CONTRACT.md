# CONTRACT: `benchmark/` (frozen test sets and measurement)

## Purpose
The measurement that every claim depends on: frozen benchmark versions, the referee, the fair LLM baseline, Farhang's prediction runner, and analysis.

## Owners
| Path | WP |
|---|---|
| `build_benchmark.py`, `v1/`, `v1-hi/` | WP-V1 |
| `referee.py` | WP-V2 |
| `prompt.py`, `probe.py`, `run_llm.py` | WP-V3 |
| `predict_farhang.py`, `analyse.py` | WP-V4 |

## Frozen data (`v1/`, `v1-hi/`)
```
benchmark.json   {version, created_at, items_sha256, gold_sha256, tokenizer_version, privacy_version,
                  n_items, n_writers, label_counts, kappa}
items.json       [{item_id, pack, masked_text, tokens:[...]}]
gold.json        [{item_id, lid:[UR|EN|OTH|IGN...], intent, urgency, entities, writer_id, source:"human"}]
near_duplicates.json
```
**After the owner approves the freeze (tag `benchmark-v1`), these files are read-only for everyone, forever.** A new version requires owner approval and a new folder (R-09).

## Normative rules
- `referee.py`, `prompt.py`, `probe.py`, `run_llm.py`, `analyse.py`: **standard library only** (R-53, NFR-08).
- `build_benchmark.py` and `predict_farhang.py` are the only files here that may import `farhang`.
- The referee refuses to run on any digest or version mismatch.
- The baseline follows ADR-0014 exactly. Live runs need `--i-have-owner-approval` and `--cap-usd`, and agents may pass that flag only after the owner approves in-session.
- Urdish and Hinglish results are never pooled (BR-13).
- Nobody looks at per-item test predictions while developing models. Only aggregate scores, after the run.

## Must not contain
Synthetic data, API keys, prompts tuned on test results, hand-edited predictions.

## Outputs
All outputs go to `results/` (see `results/CONTRACT.md`).

## Tests
`tests/benchmark/` (build guards and determinism, referee math and digests, runner with mock server, stdlib-only scan).
