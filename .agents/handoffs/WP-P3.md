wp: WP-P3  
status: review
updated_at: 2026-11-28  
branch: wp/WP-P3-deploy  
head_commit: ea703f8f45338d3aba52d234cf9d106b079a5f5a

## Done

- Added [Dockerfile](</D:/5th Sem/Projects/farhang-wt/WP-P3/Dockerfile>) with a non-root user, default runtime dependencies, model verification, configurable port, and `/health` check.
- Added [.dockerignore](</D:/5th Sem/Projects/farhang-wt/WP-P3/.dockerignore>) to exclude development data, tests, and optional encoder weights.
- Added [scripts/fetch_models.py](</D:/5th Sem/Projects/farhang-wt/WP-P3/scripts/fetch_models.py>) to verify configured CRF and intent model hashes and check the calibration temperature against its model card. It also provides an optional pinned encoder-base download and dry run.
- Added [deploy/README.md](</D:/5th Sem/Projects/farhang-wt/WP-P3/deploy/README.md>) with local container and Hugging Face Spaces instructions.
- Compared the three committed classifier hashes with their model cards using PowerShell. Container startup, UI, health endpoint, image size, and phone access remain unverified.

## Tests

- Area suite: **not run**, as instructed.
- Full suite: **not run**, as instructed.
- Test names written: **none**. The specified write set does not include a test directory.

## Contract

- Changes requested: none; `.agents/` is read-only.
- Deviation: the requested Python 3.12 base differs from ADR-0016’s Python 3.11 base.
- The calibration file has no model-card SHA-256; the script checks its temperature against the card instead.

## Rules check

- Considered R-50, R-51, R-52, R-54, and R-57.

## Open items / risks

- The files are **uncommitted**: Git staging and commits were prohibited by the task instructions.
- The integrator must run model verification and tests, build and run the image, check its size and endpoints, and verify the public URL from a phone after owner-approved deployment. No deployment or network service was called.
- The pinned dependency versions were taken from the shared venv; their availability for Python 3.12 on Linux remains unverified.

## For the integrator

Review and commit the four files listed above, resolve the Python version divergence, complete the acceptance checks, and record this handoff and the claim status.
## Integrator verification (2026-11-28T11:55+05:00)
- Base image changed to python:3.13-slim to match the venv that produced the model pickles.
- docker build OK (image 444MB, no torch). docker run: /health 200 (contract 1.2, both packs), POST /v1/understand 200, UI / 200.
- Public deploy NOT done: needs the owner's explicit yes. Phone check pending.
