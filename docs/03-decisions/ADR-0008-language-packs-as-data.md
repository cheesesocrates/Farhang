# ADR-0008: Language Packs as Validated Data + Config

**Status:** Accepted

**Context.** "Adding a language means writing a pack and running the tuning script. Zero changes to pipeline code" (DESIGN §7.1).

**Decision.**
- The pack layout follows DESIGN §7.2, plus `packs/_schema/pack.schema.json` and `packs/_template/`.
- A validator (`python -m farhang.packs validate <id>`) reports **all** errors as `file:line: field: problem`.
- The service refuses to start with an invalid pack.
- `tests/packs/test_no_pack_branches.py` greps `farhang/` for any installed pack id and fails on a match.
- Language-specific behaviour must be expressed as pack config options (phonetic substitutions, laughter patterns, slang map, number words). If a pack needs a new option, the code is generalised for every pack.

**Consequences.**
- \+ The Hinglish pack proves the mechanism with an empty `farhang/` diff.
- − Some language quirks need new generic config options before a pack can use them.
