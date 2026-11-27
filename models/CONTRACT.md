# CONTRACT: `models/` (trained artifacts)

## Purpose
Trained models loaded at startup: LID taggers per pack, the intent classifier, calibration.

## Owners
`lid/`: WP-E4 (`lid/hi-roman-en/` written by WP-K2 by recorded agreement). `intent/`: WP-M3.

## Layout
```
models/
  lid/<pack_id>/crf.pkl | encoder/        + model_card.json
  intent/<domain>/classifier.*            + model_card.json + calibration.json
```

`model_card.json` (required for every model):
```json
{"name":"lid-crf","pack":"ur-roman-en","trained_at":"…","git_sha":"…","seed":13,
 "data_sources":{"human":0,"synthetic":0,"noise":0},
 "dev_metrics":{"macro_f1":0.0},"external_models":[{"name":"…","version":"…","licence":"…"}],
 "size_bytes":0,"sha256":"…"}
```
Values are filled from the actual training run, never typed by hand.

## Rules
- Files > 5 MB are not committed. They are published as release assets (owner) and fetched at **build** time by `scripts/fetch_models.py`, with SHA-256 verification.
- Only the training scripts write here. Never hand-edit.
- Every external base model (e.g. multilingual MiniLM, xlm-roberta-base) is listed in the model card and README disclosures.
- Hinglish intent labels are never used to train anything in `intent/`.
