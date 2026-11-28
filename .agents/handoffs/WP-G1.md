wp: WP-G1
status: review
updated_at: 2026-11-28T12:05:00+05:00
branch: wp/WP-G1-graph
head_commit: 15bbb2a482026894f3e9d3a32fc530540e447cd6

## Done
- `farhang/graph/store.py`: dict-backed `MemoryGraphStore` implementing the `GraphStore`
  protocol (ADR-0006). `canonical_of`, `surfaces_of`, `concepts_of`, `phrases` (longest
  first, then lexicographic), `clusters_by_key`, `lid_override`, `add_edge`, `stats`.
  Edge precedence is human > seed > cluster with the latest human timestamp winning
  (BR-11); clustering never wins over seed; homograph surfaces take cluster edges never
  (BR-12). `add_edge` is memory-only.
- Canonical `graph.json` read/write: `write_graph_json` (sorted keys, UTF-8, LF) and
  `load_store(graph_json, overlay)`. Overlay replay from `state/overlays/<pack>.jsonl`
  (ADR-0017), sorted by `ts` so out-of-order lines still resolve to the latest edge.
  `overlay_path(cfg, pack)` derives the path from `AppConfig.paths` (falls back to the
  singular `state/overlay/` spelling only if it already exists).
- `farhang/graph/queries.py`: `explain_surface` returns the UC-07 JSON
  `{surface, pack, phonetic_key, canonical, surfaces, concepts, intents, translations,
  candidates, truncated}`, capped at 200 nodes with `truncated` (AT-07.1/07.2). Unknown
  surface -> `canonical: null` plus top-5 phonetic-key candidates. `path_for` builds
  Surface -> Canonical -> Concept -> Intent `ExplanationStep`s, de-duplicated, skipping
  non-UR tokens (FR-23). Read-only; no clustering at request time (R-34).
- `scripts/build_graph.py`: builds `packs/<id>/build/graph.json` + `build_report.md` from
  `pack.yaml`, `seed_lexicon.tsv`, `phrases.tsv`, `gazetteer.tsv`, `homographs.txt`,
  optional `translations.tsv` and `corpus/`. Canonical JSON, `--seed` (default 13),
  records git SHA and a graph sha256. **Seed-only fallback**: delegates clustering to
  `farhang.normalise.cluster.build_clusters` when implemented; while WP-E5 is a stub the
  build is seed-only and the report says so (see Open items).
- `packs/ur-roman-en/build/` and `packs/hi-roman-en/build/` regenerated: ur-roman-en
  497 surfaces / 234 canonicals / 490 variant_of / 119 phrases / 105 keys; hi-roman-en
  506 / 345 / 500 / 154 / 144. Committed (≤ 66 KB each; `.gitignore` only excludes
  `*.large.json`).
- `MemoryGraphStore` keeps its WP-00 class name and constructor, so `tests/conftest.py`,
  `farhang/packs.py`, `scripts/train_intent.py` and `tests/concepts` keep working (plus
  optional keyword-only `freq`/`canonicals`/`translations`/`aliases`).

## Tests
- command: `"D:/5th Sem/Projects/Farhang/.venv/Scripts/python.exe" -m pytest tests/graph -q`
- result: `47 passed in 1.04s`
- full suite: `149 passed in 4.94s`
- 50k-surface load test: 0.43 s call (limit 2.0 s), marked `slow`.
- Acceptance: AT-07.1 (`test_AT_07_1_explain_known_surface`, `test_AT_07_1_real_pack_pese`),
  AT-07.2 (`test_AT_07_2_unknown_surface`), precedence (7 tests), canonical JSON and overlay
  replay, 50k load < 2 s.

## Contract
- changes requested: none.
- deviations: none to `data-contracts.md`. Additive only: `load_store`, `write_graph_json`,
  `overlay_path` and read-only extras (`canonical_text`, `translations_of`, `aliases_of`) on
  `MemoryGraphStore`, all per `farhang/graph/CONTRACT.md`. `graph.json` carries extra keys
  (`aliases`, `translations`, `mode`, `seed`) that `load_store` treats as optional.

## Rules check
- R-13 (stages pure; overlay write is learning.py's job, not mine) — `add_edge` is
  memory-only, `load_store` only reads.
- R-15 (homograph guard) — build skips any cluster containing a homograph; store never
  lets a cluster edge beat seed.
- R-30/R-31 (no pack branches) — `farhang/graph/` and `build_graph.py` read pack data
  generically; no pack ids in code.
- R-34/R-35 (load < 2 s; never mutate seed files) — verified; build only reads seeds.
- R-57 (test every public function) — covered.
- No `print()` in `farhang/` (build script may print; it is offline tooling).

## Open items / risks
- **Seed-only graph**: `farhang.normalise.cluster` is still the WP-00 stub (no
  `build_clusters`), so graphs contain only `seed` edges (surface->seed canonical at
  weight 1.0). Clustering (`cluster` edges, frequent-canonical choice) will populate once
  WP-E5 lands; `build_graph.py` already consumes `build_clusters` if it returns a
  `dict`/`.clusters` mapping and honours the homograph guard. Re-run
  `python scripts/build_graph.py --all` after WP-E5 merges.
- `load_store` does not validate that `variant_of` targets exist in `canonicals`; a
  malformed build would surface at query time rather than load time. Acceptable for now.
- AppConfig's runtime state path may use `state/overlay` vs `state/overlays`; both are
  honoured (plural preferred). The `state/CONTRACT.md` says `overlays/`.

## For the integrator
- New public API: `farhang.graph.store.load_store/write_graph_json/overlay_path` and the
  `farhang.graph` re-exports. `api/main.py` and `farhang/pipeline.py` are unchanged and
  keep calling `queries.explain_surface` / `queries.path_for` with the same signatures.
- Commits (branch `wp/WP-G1-graph`): 73f6700, be15318, 737d1ef, 96f4a34, 0924bdf, 15bbb2a.
- Merge order: after WP-00 (already merged). WP-E5 should re-run the build once its
  clustering lands; no code change needed here.
