# UC-05: Inspect Pipeline Explanation

| Field | Value |
|---|---|
| Scope | API `explain=true` + Web UI Live tab |
| Level | User goal |
| Primary actor | Demo User (jury, team) |
| Priority | Must |
| Traces | FR-23, FR-24, FR-40, FR-41; NFR-10, NFR-17, NFR-18; R-59, R-58; DESIGN §0.5, §11.1 |
| Owning WPs | WP-P2 (UI), WP-P1 (API), WP-00 (explanation assembly in pipeline) |

## Stakeholders and interests

- **Jury:** sees why the system decided, not just what.
- **Team:** debugs stages visually.

## Preconditions

The UI is loaded, the API is reachable, and sample messages are configured in `web/samples.json`.

## Trigger

The user types a message (or clicks a sample) and presses Send.

## Success guarantee

The Live panel shows, for the latest message:

1. Original text with **masked spans** highlighted (placeholder chips over original offsets; raw values are never displayed).
2. Each token coloured by LID (`UR`/`EN`/`OTH` legend; colour **plus** a text label on hover/focus).
3. Under each `UR`/`EN` token, its normalised form and method (`lookup`, `inference`, `slang`, `unknown_variant`).
4. Entity chips with canonical ids and values.
5. The concept path **Surface → Canonical → Concept → Intent** with weights.
6. Intent + calibrated confidence, top-3 alternatives.
7. Urgency badge (text + accent colour), route, route reason.
8. Per-stage timing bar from `timing_ms`.

## Main success scenario

1. User enters text and presses Send (or Enter).
2. UI calls `POST /v1/understand` with `explain: true` and the selected pack.
3. API returns the response including `explanation`.
4. UI renders sections 1–8 in a single panel without page reload.
5. User hovers or focuses a token. A tooltip shows `lid`, `p`, `norm`, `cluster`, `score`, `method`, `rule`.
6. User clicks a canonical in the path → **UC-07** opens the graph neighbourhood.

## Extensions

- **3a. API returns 4xx:** UI shows the error message inline near the input. The panel keeps the previous result greyed out.
- **3b. API unreachable / 5xx:** UI shows "Service unavailable. Retry." with the `request_id` if present.
- **4a. Route `HUMAN_PRIORITY`:** the urgency badge uses the single urgency accent colour, and the reason is shown in words.
- **4b. Any `unknown_variant` token:** the token gets a dotted underline and a "Send to review" button (→ UC-06).
- **\*a. Narrow screen (< 600 px):** panel stacks vertically. No horizontal page scroll.

## Special requirements

- Visual direction per DESIGN §11.2: warm neutrals, serif headings, sans data, monospace tokens, one urgency accent. No gradients or glows (R-58).
- Keyboard-operable, contrast ≥ 4.5:1 (NFR-18).
- Renders in < 100 ms after the response arrives.

## Do / Don't

- **Do** render only what the API returns. **Do** keep the pipeline panel as the hero.
- **Don't** compute anything linguistic in the browser. **Don't** display raw PII (the API never sends it anyway).

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-05.1 | golden response fixture | all 8 sections rendered (DOM test) | `tests/web/test_live_render.js` (or manual checklist `tests/web/MANUAL.md`) |
| AT-05.2 | `explain=true` | response has `explanation` path entries `[from, to, weight]` | `tests/api/test_explain.py` |
| AT-05.3 | keyboard only | user can send, focus tokens, open path | manual checklist |
