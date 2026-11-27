# UC-17: Train and Calibrate Models

| Field | Value |
|---|---|
| Scope | `scripts/train_lid.py`, `scripts/train_intent.py`, `farhang/intent/calibrate.py`, `models/` |
| Level | User goal |
| Primary actor | Model Trainer |
| Priority | Must (floor models); Should (encoder upgrades) |
| Traces | FR-08, FR-16, FR-17; NFR-07; R-01, R-27, R-03; DESIGN §5.2 [2], [6], §8.5 |
| Owning WPs | WP-E4 (LID), WP-M3 (intent classifier), WP-M4 (calibration + combination) |

## Preconditions

1. **The benchmark is frozen** (R-01). Training never reads `benchmark/` or test-split writers.
2. Training data: human train split, synthetic (`source: synthetic`), noise-injected.

## Trigger

`python scripts/train_lid.py --pack ur-roman-en --model crf --seed 13` and `python scripts/train_intent.py --domain banking --pack ur-roman-en --seed 13`

## Success guarantee

1. `models/lid/<pack>/crf.pkl` (or encoder dir) + `model_card.json` `{trained_at, seed, data_sources:{human:n, synthetic:n, noise:n}, dev_macro_f1, git_sha}`.
2. `models/intent/banking/` classifier + `model_card.json` + `calibration.json {temperature, dev_ece_before, dev_ece_after}`.
3. `results/learning_curve.json`: accuracy at 250/500/1,000/all training examples (dev split) (DESIGN §8.5).
4. A τ proposal written to `results/tuning/tau-proposal.json`.

## Main success scenario

1. Load data via `data/loaders.py`, which **refuses** test-split writers and any path under `benchmark/`.
2. LID: build CRF features (char n-grams 1–4, shape, length, neighbours, seed-lexicon membership, rule tag). Train. Evaluate macro-F1 on dev.
3. Intent: embed normalised text with the multilingual MiniLM. Concatenate concept indicators. Train logistic regression (floor). Evaluate on dev.
4. Calibrate: fit a temperature on dev logits by minimising NLL. Record ECE before and after.
5. Combination: tune α in `final = α·p_clf + (1−α)·p_rules` on dev (grid 0..1 step 0.1). Write it to `config/intents/banking.yaml: combine.alpha` **via change request** (proposal file).
6. Learning curve: retrain at each subset size with the same seed.
7. Write model cards.

## Extensions

- **2a. GPU available and floor working:** optionally fine-tune `xlm-roberta-base` (LID) in Colab. Export to `models/lid/<pack>/encoder/`. Pack config chooses which to use.
- **3a. sentence-transformers model cannot be bundled (size):** fall back to TF-IDF char n-grams + concepts + logistic regression. Recorded in the model card.
- **\*a. Model file > 5 MB:** not committed. Stored as a release asset or downloaded at **build** time in the Dockerfile from a pinned URL with SHA-256 check. Never at request time.

## Do / Don't

- **Do** fix seeds, record data counts by source, write model cards.
- **Don't** evaluate on test while iterating. **Don't** train intent on Hinglish labels (protects the zero-label claim).

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-17.1 | loader asked for test writer data | raises `LeakageError` | `tests/data/test_loader_guard.py` |
| AT-17.2 | train twice, same seed (fixture data) | identical predictions | `tests/intent/test_train_determinism.py` |
| AT-17.3 | calibration on fixture logits | ECE after ≤ ECE before | `tests/intent/test_calibrate.py` |
