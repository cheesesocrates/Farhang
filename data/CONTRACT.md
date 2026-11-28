# CONTRACT: `data/` (collection, labelling, synthetic data, splits)

## Purpose
Produce and manage every dataset: human-written messages (test + train), annotation guidelines, synthetic/noise training data, LID token-level data, and leakage-safe splits and loaders.

## Owners
| Path | WP |
|---|---|
| `guidelines.md` | WP-D1 |
| `human/ur/`, `human/raw/` (ignored), `forms/`, `clean.py`, `annotate.py` | WP-D2 |
| `generate_synthetic.py`, `noise.py`, `synthetic/` | WP-D3 |
| `lid/`, `LICENSES.md` | WP-D4 |
| `human/hi/` | WP-D6 |
| `splits.py`, `splits/`, `loaders.py` | WP-D7 |

## Record schema (every JSONL record)
```json
{"msg_id":"ur-000123","text":"…","intent":"transfer_failed","urgency":"HIGH",
 "source":"human|synthetic|noise|external","writer_id":"w17","lang":"ur|hi|en",
 "collected_at":"2026-11-28T02:10:00+05:00","notes":null}
```
`writer_id` is required when `source == "human"`. `external` = a public human-written dataset with a compatible licence (listed in `data/LICENSES.md`), label-mapped to our intents, stored under `data/external/`; training only, never benchmark material. It is a random code, never a name.

## Normative rules
- Write `guidelines.md` **before** any labelling (DESIGN §7.4). The owner signs it off.
- Test-set messages are human-written only (R-03). Synthetic never enters `benchmark/`.
- Splits by writer and template. Exact duplicates removed across splits. Near duplicates (Jaccard ≥ 0.9) flagged (R-05).
- `loaders.py` is the **only** way training code reads data. It raises `LeakageError` for test-split writers and for any path under `benchmark/`.
- Writers use fake PII only. `clean.py` replaces anything real-looking with the canonical canaries.
- Paid API use in `generate_synthetic.py` needs the owner's approval and a cost cap.

## Must not contain (committed)
Raw form exports (`human/raw/`), real names or phone numbers, API keys.

## Tests
`tests/data/`: schema, splits, loader guard, synthetic overlap check.
