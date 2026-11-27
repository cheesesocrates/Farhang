# ADR-0009: Hybrid Intent Scoring (Calibrated Classifier + Concept Signatures)

**Status:** Accepted

**Context.** We need accuracy on Urdish (trained classifier) **and** non-trivial accuracy on a zero-label pack (rules over shared concepts, H4).

**Decision.**
1. **Classifier (floor):** multilingual MiniLM sentence embedding of the masked normalised text, concatenated with a binary concept-indicator vector, feeding logistic regression. A fine-tuned encoder is optional. Fallback if the encoder can't be bundled: TF-IDF char n-grams + concepts + logistic regression.
2. **Rule score** per intent: for each required set `R` of the intent, `s_R = 1` if `R ⊆ found` else `0`. The intent's base score is `max_R s_R`, plus `0.1 × |optional ∩ found| / max(1, |optional|)` if base > 0, capped at 1. Scores are normalised across intents by softmax (temperature 0.5) **only when at least one intent has base > 0**. Otherwise all rule scores are 0.
3. **Combination:** `p = α·p_clf_calibrated + (1−α)·p_rules`, renormalised to sum 1. When all rule scores are 0, `p = p_clf_calibrated`. α is tuned on Urdish dev (`config/intents/banking.yaml: combine.alpha`). The same α is used for every pack.
4. **Urgency** is computed separately (BR-02, BR-03), never from these scores.

**Alternatives considered.**
- Classifier only: fails H4.
- Rules only: brittle on Urdish paraphrases.

**Consequences.**
- \+ Signature matches are shown in the UI as explanation.
- − α is tuned on Urdish only. Hinglish results are reported exactly as measured.
