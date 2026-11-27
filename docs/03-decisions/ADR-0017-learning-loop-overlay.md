# ADR-0017: Learning Loop via Append-Only Overlay, No Request-Time Retraining

**Status:** Accepted

**Context.** "Correct once, fixed for everyone", live on stage, without retraining on the request path (DESIGN §5.2 [8]).

**Decision.**
- A correction becomes one or more `OverlayEdge` JSON lines in `state/overlays/<pack>.jsonl`, written under a process lock + OS file lock + fsync. They are then applied to the in-memory `GraphStore`.
- Edge precedence: human > seed > cluster. The latest human edge wins.
- Overlays are replayed at startup after `graph.json` loads.
- Intent corrections append to `state/labels/<pack>.jsonl` (masked normalised text only).
- Classifier retraining is a batch script (`scripts/train_intent.py --include-labels`).
- The API never mutates seed files (`seed_lexicon.tsv`, `phrases.tsv`).
- Request-time inference (an unseen spelling attached by score) is **not** persisted. Only humans persist edges.

**Consequences.**
- \+ Immediate effect, auditable history, no restart.
- − Overlay grows without bound. Fine at demo scale. Compaction is future work.
