# ADR-0012: Privacy First, Fail Closed, Request-Scoped Vault

**Status:** Accepted

**Context.** Masking is a headline feature for banks (DESIGN §5.2 [1]). One leak would undermine the whole pitch.

**Decision.**
- Masking is stage 1, before tokenization and everything else.
- Detector order: IBAN → CARD (Luhn) → CNIC → PHONE → EMAIL. On overlap, the earlier detector wins.
- The vault is a pydantic field with `repr=False, exclude=True`, living only on the in-memory `PrivacyResult`. Nothing in Farhang restores values.
- Any privacy error aborts the request (500). No unmasked fallback exists.
- `farhang/log.py` installs a filter that drops any record carrying `text`, `masked_text`, `original` or `vault` keys. Exceptions never include user text.
- Canary-based leak tests cover logs, responses, overlays, labels, insights, telemetry and LLM payloads.

**Consequences.**
- \+ Provable by test, demonstrable on stage.
- − Known false negatives (landlines, unusual formats) are listed in Limitations.
