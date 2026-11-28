wp: WP-P5
status: review
updated_at: 2026-11-28T18:30:00+05:00
branch: frontend
head_commit: 5f0616d (main merged in at f795705, upstream 49b4bd3)

## Done
- `frontend/`: Astro 6.4.8 static site with GSAP 3.15.1 and Three.js 0.187.0 (owner-approved dependencies).
- Landing page `/`: hero "Fig. 1" plate where a real recorded message crosses a stippled Three.js membrane from the human side (paper) to the model side (ink); each word turns into its normalised, LID-tagged token as it crosses and ripples the sheet. Then: problem section typeset as a lexicon entry from `GET /v1/graph/explain?surface=pese`; a scroll-driven 8-stage pipeline where a 16k-point form morphs per stage (shape counts come from the real response: masked spans, UR/EN/OTH shares, entity and concept counts, route); routing with three recorded examples (HANDLE, LLM with its real payload, HUMAN_PRIORITY); packs comparison (shared concepts); measured section (benchmark empty state, one request's stage timing).
- Console `/console`: Human → Farhang → Model lanes. All 8 UC-05 sections, token tooltips on hover and focus, "Send to review" for unknown variants, graph neighbourhood drawer (UC-07), Packs tab with pack switching and two-pack comparison (UC-08, "Hindi-English" label), Benchmark tab with the 404 empty state (UC-14), Insights and Review queue with corrections, homograph confirmation and dismiss (UC-06, UC-15).
- Live vs replay: `?api=`, the connection dialog, or `PUBLIC_FARHANG_API`. Replay uses only responses recorded from the real API by `frontend/scripts/record-replay.mjs`, labelled in the header and footer, read-only.
- Merged `main` (team lexicon, retrained intent model) into `frontend` with no conflicts, then re-recorded replay at `f7957056cab8`. More words now resolve by lookup and the review queue has 3 items; `pyse` is still an unknown variant, so the learning-loop demo holds.
- Deployed to Vercel (owner's request): project `farhang`, https://farhang-rust.vercel.app, status Ready, `/` and `/console` return 200 and render.

## Tests
- `npm run build`: passes, 2 pages, also after the merge. Vite warns that the Three.js chunk is over 500 kB.
- No automated frontend tests yet (`tests/web/` belongs to WP-P2).
- Checked by headless Chrome screenshots at 1440x900 and 390x844: hero animation, all 8 pipeline stages, console in replay and live mode, every tab, mobile (no horizontal scroll at 390 px).
- Live mode against a local API (`uvicorn api.main:app --port 8765`): a new message masked a phone number and routed to LLM with its payload shown; the learning loop worked end to end in the UI (`pyse` went from `unknown_variant` to `lookup → paise` after one correction). The test overlay line was then deleted from `state/`.
- Python suite not run (no Python files changed).

## Contract
- changes requested: none. The console reads contract 1.2 fields as returned.
- deviations: owner-directed ADR-0022 (Astro, hosted on Vercel) next to ADR-0015. R-58 kept: no gradients, glows or additive blending; 3D drawn as stippled ink points.

## Rules check
- R-07 (Hindi-English label), R-50 (no attribution trailers), R-51 (writes limited to `frontend/` plus owner-requested docs), R-52 (deps approved by the owner in chat), R-54 (no secrets: `.vercel/` and `.env*` are ignored), R-58 (refined by ADR-0022: signature green is brand only, red is still the only urgency colour), R-59, NFR-18 (contrast at least 4.5:1, measured after the green palette: ink/paper 15.1, soft/paper 6.2, sig-ink/paper 5.1, rubric/paper 5.6, paper/night 13.9, sig-on-ink/night 7.0, rubric-on-ink/night 7.0).
- Signature green and fonts (owner request): `#00A651` from Pakistan's flag green, green tints in all neutrals, green dots where the membrane ripples and while the morph is in flight. Type is Bodoni Moda, Atkinson Hyperlegible Next and Mono. Checked at 1440 and 390 px; no horizontal scroll on either page.

## Open items / risks
- The API is not publicly hosted yet, so the public console runs in replay mode. When WP-P3's Space is up, set `PUBLIC_FARHANG_API` in Vercel and redeploy.
- Replay data is a snapshot. Re-run `npm run record -- <api>` before the demo if the pipeline changes.
- Vercel production was redeployed from the merged branch on 2026-11-28 (deployment `farhang-biychhcqt`, status Ready).
- Calling a `localhost` API from the HTTPS site can trigger Chrome's local-network permission prompt.
- Not yet done: screen-reader pass, frame-rate check on low-end phones, a lighter Three.js chunk.
- `README.md` (WP-P4) does not mention the hosted frontend yet.

## For the integrator
- Docs edited at the owner's request: `docs/03-decisions/ADR-0022-*.md`, `docs/03-decisions/README.md`, `docs/05-agents/work-packages.md` (WP-P5 and index row), `docs/02-architecture/deployment-view.md`, `docs/README.md`.
- Nothing in `web/`, `api/`, `farhang/` or tests was touched.
