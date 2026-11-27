# CONTRACT: `tests/`

## Purpose
All automated tests. Run with `python -m pytest -q` from the repo root.

## Ownership
`tests/<area>/` belongs to the WP that owns the matching module (see `docs/05-agents/work-packages.md`). `tests/conftest.py`, `tests/fixtures/common/`, `tests/pipeline/` and `tests/architecture/` belong to WP-00. `tests/fixtures/<area>/` belongs to the area's WP.

## Layout
```
tests/
  conftest.py
  fixtures/{common,packs,privacy,tokenizer,benchmark,...}/
  architecture/  pipeline/  tokenizer/  privacy/  lid/{rules,tagger}/  normalise/  graph/
  packs/  entities/  concepts/  intent/{classifier,rules}/  router/  learning/  insights/
  config/  api/  web/  data/  benchmark/{build,referee,runner,analyse}/  scripts/<script>/
```

## Rules
- Tests are deterministic. No network (mark `network` and skip by default). No reliance on test order.
- Fixtures are written by the team. **Never copy benchmark test items into fixtures.**
- PII in fixtures uses only the canonical canaries in `tests/fixtures/common/canaries.json`.
- A test that needs another WP's unfinished module mocks it **inside your own test folder**.
- Do not edit or skip another WP's tests. If one blocks you, escalate (AGENTS §10).
- Slow tests (training, large graphs) are marked `slow`.
- Every acceptance test listed in an extended use case lives at the path named there (or the handoff explains the new path).
