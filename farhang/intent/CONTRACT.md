# CONTRACT: `farhang/intent/` (stage 6: intent and urgency)

## Purpose
Predict one of the domain intents with calibrated, combined confidence, plus urgency with reasons.

## Owners
`classifier.py`: WP-M3. `__init__.py`, `rules.py`, `calibrate.py`: WP-M4.

## Public interface
```python
predict(features: IntentFeatures, cfg: AppConfig, models: ModelBundle) -> IntentResult   # __init__.py
rule_scores(concepts, cfg) -> dict[str, float]                                          # rules.py
urgency(top_intent, concepts, cfg) -> tuple[Urgency, tuple[str, ...]]                   # rules.py
apply_temperature(logits, t) -> dict[str, float]; fit_temperature(logits, gold) -> float # calibrate.py
class IntentClassifier(Protocol): predict_logits(features) -> dict[str, float]          # classifier.py
```

## Normative behaviour
- Combination exactly per ADR-0009. α from `cfg.combine_alpha`.
- Urgency per BR-02/BR-03, in order: fraud set → CRITICAL; intent default; high set raises NORMAL → HIGH. Never lowered.
- `top` + 2 `alternatives`, sorted descending (I-8).
- Unknown intent ids from the classifier are a `ModelError`.

## Must not
- Lower urgency based on confidence (R-24).
- Hard-code α, temperature, signatures or default urgencies (they come from `config/` and `models/intent/calibration.json`).
- Train inside `predict()`. Training lives in `scripts/train_intent.py`.
- Use Hinglish intent labels anywhere (protects the zero-label claim).

## Tests
`tests/intent/classifier/` (M3), `tests/intent/rules/` and `tests/intent/test_urgency_property.py` (M4).
