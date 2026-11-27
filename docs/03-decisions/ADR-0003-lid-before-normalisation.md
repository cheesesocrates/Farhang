# ADR-0003: Language ID Before Normalisation; Normalise UR Only

**Status:** Accepted

**Context.** "me", "to", "is", "hi", "main" are words in both English and Roman Urdu. A normaliser that ignores language corrupts English (DESIGN §0.4).

**Decision.** Stage 2 tags every token. Stage 3 sends only `UR` tokens through the variant graph. `EN` tokens get lower-casing and the slang map, and `OTH` passes through. Invariants I-2 and I-3 (`data-contracts.md`) enforce this at runtime and in tests.

**Alternatives considered.**
- Joint tag-and-normalise model: needs more data than we have.
- Normalise everything and let the classifier cope: destroys English signal and makes explanations wrong.

**Consequences.**
- \+ English inside Urdu sentences stays intact.
- − LID errors propagate into normalisation. Measured by the LID metrics, and mitigated by the reviewer `LID_OVERRIDE`.
