# CONTRACT: `farhang/normalise/` (stage 3: normalisation and the variant algorithms)

## Purpose
Turn each token into its normalised form. `UR` tokens go through the pack's variant graph. `EN` tokens are lower-cased and mapped through the slang map. `OTH` tokens pass through. This folder also provides the clustering algorithms used offline by `scripts/build_graph.py`.

## Owner
WP-E5 (all files).

## Public interface
```python
normalise(tokens, tags, pack) -> list[NormToken]           # __init__.py
phonetic_key(surface, rules: PhoneticRules) -> str          # phonetic.py
score_pair(a, b, pack) -> float                             # variants.py
candidates(surface, pack, k=5) -> list[tuple[str, float]]   # variants.py
build_clusters(surfaces, pairs, pack) -> Clusters           # cluster.py (offline only)
```

## Normative behaviour
| lid | Behaviour | method |
|---|---|---|
| UR, surface in graph | canonical by precedence human > seed > cluster | `lookup` |
| UR, unseen, best candidate ≥ `thresholds.attach_threshold`, not a homograph | that cluster | `inference` |
| UR, otherwise | unchanged, flagged | `unknown_variant` |
| EN, in `slang_map` | mapped | `slang` |
| EN, otherwise | lower-cased | `lower` |
| OTH | unchanged | `passthrough` |

Phonetic key: DESIGN §6.2.1, driven **only** by `pack.phonetic` (no hard-coded Urdu rules). Pair score: DESIGN §6.2.2 with `pack.weights`.

## Must not
- Normalise non-UR tokens through the graph (R-11).
- Persist inferred attachments (only humans persist, ADR-0017).
- Infer for homographs (R-15, BR-12).
- Run clustering at request time (R-34).

## Invariants
I-2, I-3. `norm` is never empty. Output order equals input order.

## Performance
< 1 ms per message for lookups. Inference < 2 ms per unseen token.

## Tests
`tests/normalise/`, including the chaining test (kar/kare/kari stay split) and `test_en_untouched.py`.
