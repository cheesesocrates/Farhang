wp: WP-P5
status: review
updated_at: 2026-11-28T22:45:00+05:00
branch: frontend
head_commit: baa6cb6 plus the replay re-record (upstream main 53c596e merged in)

## Done
- `frontend/`: Astro 6.4.8 static site with GSAP 3.15.1 and Three.js 0.187.0 (owner-approved dependencies).
- Landing page `/` (redesigned at the owner's request: less text, bigger hero, ASCII style, heavy GSAP): a green silk curtain in Three.js pours down on load and is shown through a shared ASCII pass (smooth gradient plus mono glyphs). The cursor opens an ASCII lens on it. The hero holds only "Reads people before your model does.", one sentence (simple messages skip the LLM; the rest arrive short and structured) and one button. No token-saving number is shown until the referee measures it. Its letters fly in as ASCII noise and assemble (scramble, 3D, weight 100 to 900), the curtain takes a shockwave, then a weight wave runs through them, they thin out near the cursor, and they scatter on scroll. The nav is a balanced pill: breathing ASCII brand mark, numbered section links with an ink indicator that follows hover and the section in view, a scroll progress line. Scrolling floods the screen with the curtain for the problem statement (words fill in; spellings of paise scramble to the canonical form on hover). Then: a pinned 8-stage pipeline with a lime step bar and the 16k-point form in ASCII; route rows that open to the recorded example and the real LLM payload; the two-pack concept comparison; one request's timing as a dot-matrix total and ASCII bars; a scroll-driven marquee; and a footer with an ASCII Karakoram landscape, Minar-e-Pakistan, the flag's crescent and star, and a Quaid-e-Azam silhouette.
- Console `/console`: Human → Farhang → Model lanes. All 8 UC-05 sections, token tooltips on hover and focus, "Send to review" for unknown variants, graph neighbourhood drawer (UC-07), Packs tab with pack switching and two-pack comparison (UC-08, "Hindi-English" label), Benchmark tab with the 404 empty state (UC-14), Insights and Review queue with corrections, homograph confirmation and dismiss (UC-06, UC-15).
- Live vs replay: `?api=`, the connection dialog, or `PUBLIC_FARHANG_API`. Replay uses only responses recorded from the real API by `frontend/scripts/record-replay.mjs`, labelled in the header and footer, read-only.
- Merged `main` (team lexicon, retrained intent model) into `frontend` with no conflicts, then re-recorded replay at `f7957056cab8`. More words now resolve by lookup and the review queue has 3 items; `pyse` is still an unknown variant, so the learning-loop demo holds.
- Merged `main` again at `baa6cb6` (intent retrain on curated phrases, specificity scoring, curated concept phrases) and re-recorded replay at `baa6cb62805c`. The ur pack now has 3668 surfaces and 1347 canonicals; the three route examples still land on HANDLE, LLM and HUMAN_PRIORITY; `pyse` is still an unknown variant. One request now takes 7.1 ms on the local machine. The owner asked for this branch to be merged into `main` on 2026-11-28.
- Deployed to Vercel (owner's request): project `farhang`, https://farhang-rust.vercel.app, status Ready, `/` and `/console` return 200 and render.

## Tests
- `npm run build`: passes, 2 pages, also after the merge. Vite warns that the Three.js chunk is over 500 kB.
- No automated frontend tests yet (`tests/web/` belongs to WP-P2).
- Checked by headless Chrome screenshots at 1440x900 and 390x844: hero animation, all 8 pipeline stages, console in replay and live mode, every tab, mobile (no horizontal scroll at 390 px).
- Live mode against a local API (`uvicorn api.main:app --port 8765`): a new message masked a phone number and routed to LLM with its payload shown; the learning loop worked end to end in the UI (`pyse` went from `unknown_variant` to `lookup → paise` after one correction). The test overlay line was then deleted from `state/`.
- Python suite not run (no Python files changed).

## Contract
- changes requested: none. The console reads contract 1.2 fields as returned.
- deviations: owner-directed ADR-0022 (Astro, hosted on Vercel) next to ADR-0015. DESIGN §11.2 refined again by the owner (ADR-0022): smooth gradients allowed in WebGL and the closing band, still no glows, bloom or additive blending; all 3D goes through one ASCII pass. R-58 kept: rubric red is the only urgency colour.

## Rules check
- R-07 (Hindi-English label), R-50 (no attribution trailers), R-51 (writes limited to `frontend/` plus owner-requested docs), R-52 (deps approved by the owner in chat), R-54 (no secrets: `.vercel/` and `.env*` are ignored), R-58 (refined by ADR-0022: signature green is brand only, red is still the only urgency colour), R-59, NFR-18 (contrast at least 4.5:1, measured after the green palette: ink/paper 15.1, soft/paper 6.2, sig-ink/paper 5.1, rubric/paper 5.6, paper/night 13.9, sig-on-ink/night 7.0, rubric-on-ink/night 7.0).
- Redesign palette (owner request): cream paper, flag green `#01411C` surfaces, a ramp to `#00A651` and lime `#C6F24E`; measured ink/paper 15.3, soft/paper 6.4, sig-ink/paper 5.2, rubric/paper 5.7, paper/flag 10.4, on-ink-soft/flag 6.2, lime/flag 9.1, ink/lime 13.5. Fonts: Big Shoulders, Recursive (sans and mono axis), Doto. Checked at 1440 and 390 px; no horizontal scroll.
- Earlier pass, superseded: `#00A651` from Pakistan's flag green, green tints in all neutrals, green dots where the membrane ripples and while the morph is in flight. Type is Bodoni Moda, Atkinson Hyperlegible Next and Mono. Checked at 1440 and 390 px; no horizontal scroll on either page.

## Open items / risks
- The API is not publicly hosted yet, so the public console runs in replay mode. When WP-P3's Space is up, set `PUBLIC_FARHANG_API` in Vercel and redeploy.
- Replay data is a snapshot. Re-run `npm run record -- <api>` before the demo if the pipeline changes.
- Vercel production was last deployed from `9ebf852` (deployment `farhang-o95664kkk`). Later copy changes and the re-recorded replay are not deployed until the owner says so.
- Calling a `localhost` API from the HTTPS site can trigger Chrome's local-network permission prompt.
- Not yet done: screen-reader pass, frame-rate check on low-end phones (the hero renders two passes per frame), a lighter Three.js chunk.
- `README.md` (WP-P4) does not mention the hosted frontend yet.

## For the integrator
- Docs edited at the owner's request: `docs/03-decisions/ADR-0022-*.md`, `docs/03-decisions/README.md`, `docs/05-agents/work-packages.md` (WP-P5 and index row), `docs/02-architecture/deployment-view.md`, `docs/README.md`.
- Nothing in `web/`, `api/`, `farhang/` or tests was touched.
