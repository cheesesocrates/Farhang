# ADR-0002: One Tokenizer, Run on Masked Text, Offsets Mapped to the Original

**Status:** Accepted. **Refines** DESIGN §5.1, where Ingest/tokenizer is drawn before Privacy.

**Context.** Tokenizer differences must never become an experimental variable (§5.2 [0]). PII patterns span characters the tokenizer would split ("0300-1234567", "4111 1111 …"). Placeholders must be atomic tokens tagged OTH. The baseline LLM receives masked text (§9.4).

**Decision.** Stage 0 (`ingest.prepare`) applies NFC and builds an offset map. Stage 1 (privacy) masks the NFC text. Then `tokenizer.tokenize(masked_text, offset_map)` runs. It is the **only** tokenizer in the repository, used by inference, training, data tools, `build_benchmark.py` and the baseline prompt builder. Token offsets always refer to the original message. `TOKENIZER_VERSION` and `PRIVACY_VERSION` are recorded in `benchmark.json`.

**Alternatives considered.**
- Tokenize first, then mask tokens: phone and card numbers get split across tokens and are missed.
- Model tokenizers (XLM-R subwords): they differ per model, so results are not comparable.

**Consequences.**
- \+ Identical tokens everywhere, and PII is never fragmented. UI highlighting still works on the original text.
- − Any tokenizer or privacy change after the freeze requires a new benchmark version.
