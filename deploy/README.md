# Container deployment

The default image contains the committed CRF and TF-IDF models and verifies their
model-card hashes during the build. It does not install the optional encoder's
runtime dependencies. The image uses an unprivileged user and one Uvicorn worker.

From the repository root, build and run locally:

```sh
docker build -t farhang:local .
docker run --rm -p 7860:7860 -e PORT=7860 farhang:local
```

Open `http://localhost:7860/` and `http://localhost:7860/health`. Inspect the
image size with `docker image inspect farhang:local --format '{{.Size}}'`.
The image's `/app/state` is ephemeral: feedback overlays and insights reset when
the container is replaced or restarted without a persistent volume.

## Hugging Face Spaces (ADR-0016)

**Requires the owner's explicit approval before running:** create a Docker SDK
Space in the Hugging Face UI, then publish this repository to that Space using
the Space's Git URL. Replace the placeholders with the approved Space URL and
the branch to publish:

```sh
git remote add hf <SPACE_GIT_URL>
git push hf <APPROVED_BRANCH>:main
```

In the Space settings select Docker SDK and port `7860`. After the build, open
the Space URL and `/health` from a phone on mobile data and record the time.
The Space's storage is ephemeral unless a persistent volume is configured.

## Optional encoder base

`python scripts/fetch_models.py` verifies the default models. To preview an
optional Hugging Face base download without network access, run:

```sh
python scripts/fetch_models.py --encoder --revision <40-character-commit-sha> --dry-run
```

Omit `--dry-run` to download the pinned base with `huggingface_hub` installed
separately. This base is not the trained LID encoder: the trained weights and
tokenizer are separate artifacts, and the default image excludes them. The
encoder download is not needed for the default runtime.
