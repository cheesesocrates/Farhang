# ADR-0015: Static HTML + Vanilla JS Frontend Served by FastAPI

**Status:** Accepted

**Context.** DESIGN §12 allows React+Vite or plain HTML/JS ("whichever the UI owner ships fastest"). We have one container.

**Decision.**
- `web/index.html`, `web/styles.css`, and ES modules `web/js/{api,live,packs,benchmark,insights,review}.js`. No build step.
- Served by FastAPI `StaticFiles`.
- Cytoscape.js and Vega-Lite (+ vega, vega-embed) are loaded from a CDN at exact pinned versions with SRI hashes.
- Fonts from Google Fonts: one serif for headings, one sans for data, one mono for tokens.
- All data comes from the API. The browser does no linguistic processing.

**Alternatives considered.** React+Vite: a build toolchain and Node in the image or a separate deploy.

**Consequences.**
- \+ No toolchain, instant deploy, same origin as the API.
- − Manual DOM code, kept modular per tab.
