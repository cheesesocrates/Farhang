# ADR-0010: Temperature Scaling; τ Chosen on Dev for a Precision Target

**Status:** Accepted

**Context.** Routing depends on confidence (DESIGN §5.2 [6]–[7]). Raw softmax scores are over-confident.

**Decision.**
- Fit one temperature T on dev classifier logits by minimising NLL (`intent/calibrate.py`). Record ECE before and after.
- Routing uses the **combined** confidence (ADR-0009) built from calibrated classifier probabilities.
- τ is the smallest threshold whose HANDLE precision on dev is ≥ `target_precision` (default 0.95). It is proposed by `tune_pack.py`/`train_intent.py` and written to `config/router.yaml` through a change request.
- If no τ achieves the target, τ = 1.01 (no automatic HANDLE), and this is reported.

**Consequences.**
- \+ Predictable routing behaviour, tunable after freeze as a config fix.
- − A small dev set gives a noisy τ, so we report the dev precision CI next to it.
