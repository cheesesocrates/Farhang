# CONTRACT: `frontend/` (Astro showcase site and console)

## Purpose
The public face of Farhang for the jury and for clients: a landing page that explains the layer between people and models, and a console that sends messages through the real API and shows every stage (DESIGN §11, UC-05 to UC-08, UC-14, UC-15). Hosted on Vercel as a static site (ADR-0022).

`web/` (WP-P2) remains the no-build UI served inside the container (ADR-0015). This folder does not replace or edit it.

## Owner
WP-P5. Branch `frontend` on the owner's fork, by the owner's instruction.

## Layout
```
frontend/
  astro.config.mjs          static output
  package.json              astro, gsap, three (exact versions)
  public/favicon.svg
  scripts/record-replay.mjs records real API responses into src/data/replay.json
  src/
    data/replay.json        real responses, with recorded_at and source_commit
    layouts/Base.astro      fonts, meta, js class
    components/             Masthead, Footer
    pages/index.astro       landing page (content rendered at build time from replay.json)
    pages/console.astro     Live, Packs, Benchmark, Insights & Review
    lib/api.js              API client: live mode, or replay of recorded responses
    lib/view.js             pure display helpers (no linguistics)
    lib/dom.js              DOM builder (textContent only)
    scripts/landing.js      GSAP timelines and ScrollTrigger
    scripts/console/*.js    console controller, Live renderer, other tabs
    scripts/gl/*.js         Three.js stipple shaders: membrane, morph, shapes
    styles/*.css            tokens on :root, landing, console
```

## Normative behaviour
- **Render only what the API returns.** No linguistic computation in the browser. Display helpers may filter, count and format fields.
- **Two modes, always labelled.** *Live* when an API base is set (`?api=`, the connection dialog, or `PUBLIC_FARHANG_API` at build time) and `/health` is ok. Otherwise *Replay*, which serves only responses recorded from the real API, with the record date and commit shown in the header pill and footer. Replay never invents a response: any text that is not a recorded sample gets an inline "connect an API" message. Replay is read-only for feedback and dismiss.
- **No benchmark numbers without `scores.json`.** The Benchmark tab and the landing page show "No results yet: run the referee" on 404. No numeric literals for results (AT-14.1).
- The Live tab shows all 8 sections of UC-05. Unknown variants get a dotted underline and "Send to review".
- Hinglish is labelled "Hindi-English" (R-07).
- Urgency uses text plus the single rubric accent (NFR-18). The accent is used for nothing else, including in WebGL.
- Errors are inline. No `alert()`, `confirm()` or `prompt()`; the homograph confirmation is an in-page checkbox.
- Raw private data is never displayed: masked spans are replaced by placeholder chips over the original offsets.

## Visual direction (DESIGN §11.2, R-58, refined by ADR-0022 at the owner's request)
Green-tinted paper and ink, a deep green "night" for the model side, and one signature green from Pakistan's flag made vibrant (`--sig`). Signature green is brand only: it never encodes meaning, and on paper it is used for fills and dots, while text and focus rings on paper use `--sig-ink` (5.1:1). Rubric red is still the only urgency colour. Bodoni Moda for headings, Atkinson Hyperlegible Next for data and inputs, Atkinson Hyperlegible Mono for tokens, Noto Nastaliq Urdu for the wordmark only. 3D is drawn as **stippled ink dots** (Three.js points with lighting-driven dot size), never gradients, glows, bloom or additive blending. LID is encoded by shape (filled, outlined, dashed) plus a text label, never by colour alone. Contrast of every text pair is at least 4.5:1. No horizontal scroll at 360 px.

## Must not
- Store PII or message text in `localStorage`. Only the API base URL (localStorage) and the active pack id (sessionStorage) are stored.
- Hard-code API responses outside `src/data/replay.json`, which must come from `scripts/record-replay.mjs`.
- Present replayed data as live.
- Include benchmark test items as samples.

## Commands
```
npm install
npm run dev            # http://localhost:4321
npm run build          # dist/
npm run record -- http://127.0.0.1:8000   # API must be running
```
