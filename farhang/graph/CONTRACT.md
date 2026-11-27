# CONTRACT: `farhang/graph/` (knowledge graph store and queries)

## Purpose
Hold each pack's Surface/Canonical/Phrase layers and links to the shared concepts. Answer lookups fast. Apply human overlay edges. Explain paths.

## Owner
WP-G1 (also owns `scripts/build_graph.py` and generated `packs/*/build/`).

## Public interface
`GraphStore` protocol, `OverlayEdge`, `explain_surface()`, `path_for()`, exactly as in `data-contracts.md` §4. Plus `load_store(graph_json: Path, overlay: Path | None) -> GraphStore` and `write_graph_json(...)` for the build script.

## Normative behaviour
- Precedence: human (latest `ts`) > seed > cluster (highest weight) (BR-11).
- Homographs: no `cluster` edges (BR-12).
- `phrases()` returns token tuples sorted by length descending, then lexicographically (stable).
- `add_edge()` mutates memory only. Persistence is the caller's job (`learning.py`) **before** calling it.
- `graph.json` is canonical JSON (sorted keys, UTF-8, LF).

## Must not
- Write any file at request time.
- Know about specific packs or languages.
- Depend on Kuzu unless an ADR supersedes ADR-0006.

## Performance
Load + overlay replay < 2 s for 50k surfaces. Lookups O(1).

## Tests
`tests/graph/` (precedence, homographs, load time, explain queries, overlay replay).
