# CONTRACT: `api/` (HTTP service)

## Purpose
FastAPI application: validates requests, calls the core library, maps results and errors to the HTTP contract, serves the static UI.

## Owner
WP-P1.

## Layout
```
api/
  main.py          app factory, startup per runtime-scenarios RS-5, static mount, error handlers
  schemas.py       request/response models matching docs/02-architecture/api-specification.md
  deps.py          dependency injection of Pipeline, ReviewQueue, packs, config
  routes/
    understand.py  feedback.py  review.py  packs.py  graph.py  insights.py  benchmark.py  health.py
```

## Normative behaviour
- Response shapes and error codes **exactly** as in `api-specification.md`. Any change goes through a change request to WP-00 (contract).
- Startup: load config → packs → models → warm up → ready. Fail fast on any error (exit non-zero).
- The sync pipeline runs in the threadpool (`run_in_threadpool`). One Uvicorn worker.
- `X-Request-Id` on every response.
- Error `detail` strings are fixed messages. Never echo user input.

## Must not
- Contain linguistic logic (no regex on text, no thresholds, no routing decisions).
- Log request bodies, `text`, `masked_text` or the vault.
- Call any LLM or external network service.
- Read `state/` or `models/` paths directly. Use `AppConfig.paths` through the core library.

## Interfaces
In: HTTP. Out: `farhang.pipeline.Pipeline`, `farhang.learning`, `farhang.graph.queries`, `farhang.insights`, `results/scores.json` (read-only, benchmark endpoint).

## Tests
`tests/api/`: contract tests per endpoint, validation (AT-01.3–01.5), robustness (NFR-21), health (AT-18.1), explain (AT-05.2), benchmark endpoint (AT-14.2).
