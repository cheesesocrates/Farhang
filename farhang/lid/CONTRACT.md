# CONTRACT: `farhang/lid/` (stage 2: word-level language ID)

## Purpose
Label every token `UR`, `EN` or `OTH` with a probability and a source.

## Owners
`rules.py`: WP-E3. `__init__.py`, `crf.py`, `encoder.py`: WP-E4.

## Public interface
```python
tag(tokens: Sequence[Token], pack: Pack) -> list[LidTag]          # __init__.py
rule_tag(token: Token, pack: Pack) -> LidTag | None                # rules.py
```
`tag()` runs `rule_tag` on each token. Tokens returning `None` go to the model selected by `pack.yaml: lid.model` (`crf` default, `encoder` optional), batched per message.

## Rules (normative)
| Token | Result |
|---|---|
| `kind` ∈ {number, amount, url, hashtag, mention, emoji, placeholder, punct} | `OTH`, p = 1.0, `source="rule"`, `rule=<kind>` |
| laughter (pack regex list `pack.yaml: lid.laughter`) | `OTH`, `rule="laughter"` |
| `kind == "arabic_script"` | `UR`, `rule="script_arabic"` |
| `pack.graph.lid_override(surface)` is set | that label, p = 1.0, `source="override"` |
| otherwise | model |

## Must not
- Use the variant graph for anything except `lid_override`.
- Tag words by rule (no "if word in english_dictionary" hacks). That is the model's job, with seed-lexicon membership as a **feature**.
- Load models at call time. Load once via the `ModelBundle`.

## Invariants
`len(output) == len(tokens)`; `output[i].idx == tokens[i].idx`; placeholders are always `OTH`/`rule`; p ∈ [0, 1].

## Performance
`tag()` < 5 ms for 30 tokens on CPU.

## Tests
`tests/lid/rules/` (E3), `tests/lid/tagger/` (E4).
