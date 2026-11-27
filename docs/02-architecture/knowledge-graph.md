# Knowledge Graph

Refines DESIGN §6. Storage decision: ADR-0006 (NetworkX in memory, JSON on disk, behind the `GraphStore` protocol; Kuzu optional and cut first).

## 1. Node and edge schema

| Node | Properties | Stored in |
|---|---|---|
| `Surface` | `text`, `pack`, `freq`, `script` (`latin`/`arabic`) | `packs/<id>/build/graph.json` |
| `Canonical` | `text`, `pack`, `lid`, `cluster_id` | same |
| `Phrase` | `text`, `tokens`, `pack` | same |
| `Concept` | `id`, `gloss_en`, `gloss_ur` | `config/concepts.yaml` (loaded into every pack's store as shared nodes) |
| `Intent` | `id`, `domain`, `default_urgency`, `action_template` | `config/intents/<domain>.yaml` |
| `Entity` | `id`, `type`, `canonical_name` | `packs/<id>/gazetteer.tsv` (ids) |
| `Pack` | `id`, `languages`, `scripts`, `version` | `packs/<id>/pack.yaml` |

| Edge | From → To | Properties | Created by |
|---|---|---|---|
| `VARIANT_OF` | Surface → Canonical | `weight`, `source`, `count` | seed, clustering, human overlay |
| `EXPRESSES` | Canonical/Phrase → Concept | `weight`, `source` | `phrases.tsv`, human overlay |
| `SIGNALS` | Signature → Intent | `weight`, `required`, `optional` | `config/intents/*.yaml` |
| `ALIAS_OF` | Surface → Entity | `source` | `gazetteer.tsv` |
| `TRANSLATES` | Canonical(A) → Canonical(B) | `source` | optional `translations.tsv` |
| `LID_OVERRIDE` | Surface → Lid | `source=human` | overlay only |
| `IN_PACK` | Surface/Canonical → Pack | | implicit (separate store per pack) |

## 2. Physical layout

- One `GraphStore` instance **per pack**, holding that pack's layers 1–2 plus references to the shared concepts and intents.
- `graph.json` format (written by `scripts/build_graph.py`, canonical JSON):

```json
{"pack":"ur-roman-en","version":"1.0","built_at":"…","build_sha":"…",
 "surfaces":{"pese":{"freq":41,"script":"latin"}},
 "canonicals":{"UR:paise":{"text":"paise","lid":"UR"}},
 "variant_of":[["pese","UR:paise",0.91,"cluster",41]],
 "phrases":[["kat gaye",["kat","gaye"]]],
 "expresses":[["kat gaye","DEBITED",1.0,"seed"]],
 "keys":{"ps":["UR:paise","UR:pyasa"]}}
```

- Overlay: `state/overlays/<pack>.jsonl`, one `OverlayEdge` per line, replayed after `graph.json` loads.

## 3. Edge precedence (BR-11)

When a surface has several candidate canonicals:

1. `human` edges (latest `ts` wins among humans)
2. `seed` edges
3. `cluster` edges (highest weight wins)

Homographs (`homographs.txt`): clustering never creates `VARIANT_OF` from or to them. Only `seed` and confirmed `human` edges are allowed (BR-12).

## 4. Variant graph construction (`scripts/build_graph.py`)

1. Load the seed lexicon → `seed` edges (weight 1.0).
2. Count surfaces in the pack corpus + all non-test training text (never benchmark text).
3. Compute the phonetic key for every surface (DESIGN §6.2.1, rules from `pack.yaml`).
4. Candidate pairs: same key, or keys at edit distance 1.
5. Score each pair: `w1·key_match + w2·(1 − norm_edit) + w3·context_cos + w4·lid_agreement` (weights from `pack.yaml: tuned`).
6. Keep edges ≥ `edge_threshold`. Connected components → clusters.
7. Split any cluster whose internal minimum link score < `split_threshold` (average-linkage split until satisfied).
8. Exclude homographs from merging.
9. Canonical = seed canonical if any member is in the seed. Otherwise the most frequent surface.
10. Write `graph.json` and `build_report.md` (cluster count, size histogram, 30 largest clusters for human inspection).

## 5. Request-time inference for an unseen `UR` token

1. `key = phonetic_key(token)`.
2. Candidate clusters: `clusters_by_key(key)` ∪ clusters for keys at edit distance 1.
3. Score the token against each cluster's canonical and its top-3 surfaces, then take the max.
4. If best ≥ `attach_threshold` → `method="inference"`, `cluster=best`. The graph is **not** modified (attachment is not persisted; only humans persist).
5. Else → `method="unknown_variant"`, `norm = token`.

## 6. Queries the system needs

| Query | Used by | Function |
|---|---|---|
| Surface → canonical (+ weight, source) | normalise | `GraphStore.canonical_of` |
| Canonical → surfaces | UC-07, review candidates | `surfaces_of` |
| Canonical/phrase → concepts | concepts | `concepts_of` |
| All phrases longest-first | concepts | `phrases` |
| Key → clusters | normalise inference | `clusters_by_key` |
| Explain path for a result | UC-05 | `queries.path_for` |
| Neighbourhood of a surface | UC-07 | `queries.explain_surface` |
| Human edges since T | UC-15 | overlay scan in `insights.py` |
| Intents reachable from a concept set | intent rules | `intent/rules.py` over `cfg.intents` (not the graph store) |

## 7. Performance targets

- Load `graph.json` + overlay replay < 2 s per pack (NFR-02). Target pack size: ≤ 50k surfaces.
- `canonical_of` O(1) dict lookup. `phrases()` precomputed once, sorted by length descending.
