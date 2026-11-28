# Deployment View

Decision: ADR-0016.

## 1. Runtime topology

| Node | What runs | Notes |
|---|---|---|
| Container (Hugging Face Spaces, Docker SDK; fallback Render/Railway) | `uvicorn api.main:app --host 0.0.0.0 --port 7860 --workers 1` | CPU, ≥ 2 GB RAM |
| Inside the container | FastAPI app, core library, packs, models, static `web/` | One process |
| Container filesystem | `/app/state/` for overlays, labels, insights | Ephemeral on free tiers. Acceptable for the demo. Documented in Limitations |
| Browser | `web/index.html` + JS from the same origin; Cytoscape/Vega from a pinned CDN | Container UI |
| Vercel (static, ADR-0022) | `frontend/dist/`: landing page and console | Public showcase. Calls the API at a configurable base URL; replays recorded real responses when none is reachable |

## 2. Build

| Step | Detail |
|---|---|
| Base image | `python:3.11-slim` |
| Dependencies | `pip install --no-cache-dir -r requirements.txt` (pinned versions) |
| Models | Copied from `models/` if committed, or downloaded at **build time** from pinned URLs with SHA-256 verification (`scripts/fetch_models.py`) |
| Packs | `packs/*/build/graph.json` built in CI or committed (if ≤ 5 MB) |
| Static UI | `web/` copied, served by FastAPI `StaticFiles` at `/` |
| Env vars | `FARHANG_ENV=prod`, `FARHANG_STATE_DIR=/app/state`. No LLM keys in the product image |
| Health | `GET /health` used by the platform |

## 3. Environments

| Env | Where | Purpose |
|---|---|---|
| local | developer machine, `uvicorn --reload` | development |
| ci | GitHub Actions (optional) | `pytest`, referee reproducibility, image build |
| demo | HF Spaces public URL | jury link, video |
| showcase | Vercel project `farhang`, https://farhang-rust.vercel.app (from branch `frontend`) | landing page and console; set `PUBLIC_FARHANG_API` or `?api=` to go live |

## 4. Operational rules

- Deploy v1 by 16:00 PKT. Freeze features at 19:00 PKT (DESIGN §14.2).
- After submission, only config/environment fixes (DESIGN §4).
- Keep a recorded video as a fallback if the platform is down during judging.
- Check from a phone on mobile data, and log it in the WP-P3 handoff (NFR-11).
