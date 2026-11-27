# UC-18: Check Health and Installed Packs

| Field | Value |
|---|---|
| Scope | Startup sequence, `GET /health`, `GET /v1/packs` |
| Level | User goal |
| Primary actor | Operator |
| Priority | Must |
| Traces | FR-25, FR-30; NFR-02, NFR-11, NFR-12; DESIGN §10.2, §15 |
| Owning WPs | WP-P1 (endpoints), WP-E6 (pack validation), WP-00 (startup wiring), WP-P3 (deploy) |

## Trigger

The container starts, or an operator/uptime check calls `/health`.

## Success guarantee

- `GET /health` → 200 `{"status":"ok","packs":["ur-roman-en@1.0","hi-roman-en@1.0"],"models":{"lid":{...},"intent":"..."},"contract_version":"1.0","git_sha":"…","uptime_s":…}`.
- `GET /v1/packs` → list with `id`, `languages`, `scripts`, `version`, `tuned`, `intent_labels`, `n_surfaces`, `n_canonicals`.

## Main success scenario (startup)

1. Load `config/` (concepts, intents, router). Validate against the schemas.
2. For each folder in `packs/` not starting with `_`: validate, load the graph, replay the overlay, load the LID model.
3. Load the intent classifier and calibration.
4. Warm up: run the pipeline once on a built-in sample per pack.
5. Log `ready in X s` (no message content). Start serving.

## Extensions

- **1a/2a/3a. Any validation or load error:** log `file: field: problem` and **exit non-zero**. Do not serve partially (fail fast). The platform shows the failed deploy.
- **\*a. `/health` during warm-up:** 503 `{"status":"starting"}`.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-18.1 | valid config | `/health` 200 with packs | `tests/api/test_health.py` |
| AT-18.2 | broken fixture pack | startup raises with the pack name | `tests/packs/test_startup_fail_fast.py` |
