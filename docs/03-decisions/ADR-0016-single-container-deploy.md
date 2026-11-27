# ADR-0016: Single Docker Container on Hugging Face Spaces

**Status:** Accepted

**Context.** Judges need one working link that opens from a phone on mobile data (DESIGN §15).

**Decision.**
- One `Dockerfile`: `python:3.11-slim`, port 7860, one Uvicorn worker.
- Primary host: Hugging Face Spaces (Docker SDK). Fallback: Render or Railway with the same image.
- Models are baked in at build time (pinned URLs + SHA-256), never downloaded per request.
- `/app/state` is ephemeral on free tiers. This is documented in Limitations.

**Consequences.**
- \+ One link, one artifact.
- − Overlays and insights reset on restart. Acceptable for the demo, and disclosed.
