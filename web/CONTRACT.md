# CONTRACT: `web/` (single-screen UI)

## Purpose
The demo and inspection UI: Live, Packs, Benchmark, Insights & Review tabs (DESIGN §11). Static files served by the API.

## Owner
WP-P2.

## Layout
```
web/
  index.html
  styles.css
  samples.json          one-click sample messages (written by the team; never benchmark test items)
  js/
    api.js  live.js  packs.js  benchmark.js  insights.js  review.js  graph.js  util.js
```

## Normative behaviour
- Render only what the API returns. No linguistic computation in the browser.
- The Live panel shows all 8 sections of UC-05. The pipeline panel is the hero.
- The Benchmark tab reads `GET /v1/benchmark` only. **No numeric literals for results** (AT-14.1).
- Hinglish numbers are labelled "Hindi-English" (R-07).
- Urgency is shown with text + the single accent colour (NFR-18).
- Errors are shown inline. No `alert()`, `confirm()` or `prompt()` (use in-page dialogs).
- External libraries: Cytoscape.js, Vega-Lite/vega/vega-embed at **exact pinned versions** from cdnjs/jsdelivr with SRI. Fonts from Google Fonts.

## Visual direction (DESIGN §11.2)
Warm neutrals (paper white, warm grey), one ink colour, one urgency accent. Serif headings, clean sans for data, monospace for tokens. Generous whitespace. **No** gradients, glows, robot illustrations or chat-bubble clichés. Colours defined as CSS custom properties on `:root`. Works at 360 px width with no horizontal scroll.

## Must not
- Store PII or message text in `localStorage`.
- Hard-code API responses (except test fixtures under `tests/web/`).
- Use a build step (ADR-0015).

## Tests
`tests/web/` (render from `tests/fixtures/common/understand_golden.json`, no-literals check) + `tests/web/MANUAL.md` checklist (keyboard, contrast, mobile).
