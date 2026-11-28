# ADR-0022: Astro Showcase Frontend on Vercel, Alongside the Static `web/` UI

**Status:** Accepted (2026-11-28, by the owner's direct instruction). Refines ADR-0015; does not supersede it for the container.

**Context.** The owner asked for a first-iteration frontend built with Astro and GSAP, with smooth 3D (Three.js, dots rather than low-poly meshes), a starting page that explains the product as a layer between people and AI models, hosted on the owner's Vercel. ADR-0015 chose a no-build vanilla UI in `web/`, served by FastAPI inside the single container (ADR-0016), and that UI is owned by WP-P2. The API is not yet publicly deployed.

**Decision.**
- New folder `frontend/` (WP-P5): Astro 6 static site, GSAP 3 (ScrollTrigger, SplitText) and Three.js. Exact versions in `frontend/package.json`.
- Two pages: `/` (landing) and `/console` (Live, Packs, Benchmark, Insights & Review).
- Hosted on Vercel as static files. The console calls the Farhang API at a configurable base URL (CORS is open in v1, per the API spec).
- When no API is reachable, the console **replays real responses** recorded from the API by `frontend/scripts/record-replay.mjs`, labelled with the record time and source commit. Replay is read-only.
- 3D is rendered as stippled ink points with a custom shader, which keeps DESIGN §11.2 (no gradients, glows or robot imagery).
- Visual identity (owner direction, 2026-11-28): a signature green taken from Pakistan's flag (`#01411C`) and made more vibrant (`#00A651`), plus a green tint in the paper, ink and night surfaces. This refines R-58's "one accent for urgency" for `frontend/` only: green is a brand colour and never carries meaning, and rubric red stays the only urgency colour. Type is Bodoni Moda (headings), Atkinson Hyperlegible Next (data) and Atkinson Hyperlegible Mono (tokens), chosen because Hyperlegible keeps similar letters apart when the product is comparing spellings.
- Redesign (owner direction, 2026-11-28, second pass): less text, a bigger hero, smooth green gradients on the 3D, an ASCII style throughout, heavy GSAP motion, and a footer with a landscape and Quaid-e-Azam. This further refines DESIGN §11.2 for `frontend/` only: smooth gradients are now allowed in WebGL and in the closing band, still with no glows, bloom or additive blending. All 3D goes through one ASCII pass so it reads the same everywhere. Type changes to Big Shoulders (headlines), Recursive (reading text, with its mono axis for labels and data, so similar letters stay distinct) and Doto (big numerals), because the owner found the earlier choices looked generated. Rubric red stays the only urgency colour.
- `web/` and ADR-0015 stay as they are for the container. The container does not need Node.

**Alternatives considered.**
- Rewrite `web/` in Astro: breaks the no-build container and WP-P2's write set.
- Serve the Astro build from FastAPI: would need Node in the image or a committed `dist/`.
- Deploy the Python API on Vercel functions: model and dependency size are close to the function limit, and WP-P3 already targets HF Spaces.

**Consequences.**
- \+ A public link for judges right now, even before the API is hosted.
- \+ The full UC-05 inspection works against any running API, including `localhost`.
- − Two UIs to keep in step with `api/schemas.py`. The console reads contract fields defensively and shows the contract version.
- − Replay data goes stale when the pipeline changes. Re-run `npm run record` against the current API before a demo.
- − Calling a local API from the hosted HTTPS page can trigger the browser's local-network permission prompt.
