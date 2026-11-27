# ADR-0006: NetworkX + JSON Graph Behind a GraphStore Protocol

**Status:** Accepted

**Context.** DESIGN §6.3 allows Kuzu or NetworkX. Kuzu is cut item 5. The graph must load in < 2 s per pack.

**Decision.** The default implementation is in-memory dicts (NetworkX where traversal helps), built from `packs/<id>/build/graph.json` plus overlay replay. All access goes through the `GraphStore` protocol (`data-contracts.md` §4), so a Kuzu implementation can be added later without touching any stage.

**Alternatives considered.**
- Kuzu now: setup risk, and a teammate must already know it.
- A graph server (Neo4j): an extra service, which breaks the single-container rule.

**Consequences.**
- \+ Zero setup, O(1) lookups.
- − The DESIGN §6.3 Cypher examples are implemented as Python functions in `graph/queries.py`.
