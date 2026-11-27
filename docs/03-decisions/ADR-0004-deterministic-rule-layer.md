# ADR-0004: Deterministic Rule Layer for Conventions

**Status:** Accepted

**Context.** Numbers, URLs, hashtags, mentions, laughter, emoji and placeholders are deterministic (DESIGN §0.6). A model only adds errors on them.

**Decision.** `farhang/lid/rules.py` tags them `OTH` with `p = 1.0`, `source = "rule"` and a rule name, before any model runs. The same layer tags Arabic-script tokens `UR` (rule `script_arabic`) and applies reviewer `LID_OVERRIDE`s (`source = "override"`). Language-specific lists (laughter variants, slang) live in `pack.yaml`, not in code. Amount and date values are extracted by rules in `entities.py` from the pack's `numbers.yaml`.

**Alternatives considered.** Let the tagger learn conventions: unnecessary errors and weaker explanations.

**Consequences.**
- \+ Perfect precision on conventions, fully explainable.
- − Rule lists need upkeep. They live in pack config.
