# ADR-0005: CRF Floor LID; Encoder Optional

**Status:** Accepted

**Context.** We may have no GPU. Training must take minutes. CPU inference must fit the latency budget.

**Decision.** Ship a `sklearn-crfsuite` CRF with features: char n-grams (1–4), word shape, length, neighbour tokens (±2), seed-lexicon membership and the rule-layer tag. `xlm-roberta-base` token classification is an optional upgrade (cut item 3). It is selected per pack in `pack.yaml: lid.model` only if it beats the CRF on dev macro-F1.

**Alternatives considered.**
- Encoder only: GPU dependency and a bigger image.
- Lexicon only: fails on unseen spellings.

**Consequences.**
- \+ A reliable floor within hours.
- − Lower ceiling than an encoder. Reported as measured.
