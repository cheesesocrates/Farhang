# UC-02: Mask Private Data

| Field | Value |
|---|---|
| Scope | `farhang/privacy.py` |
| Level | Subfunction (included by UC-01; reused by benchmark input preparation in UC-11/UC-13) |
| Primary actor | Pipeline (on behalf of Client Application) |
| Priority | Must (never cut) |
| Traces | FR-03, FR-04, FR-05; NFR-03, NFR-04; BR-10; R-20, R-21, R-22, R-25; DESIGN §5.2 [1]; ADR-0012 |
| Owning WP | WP-E2 |

## Stakeholders and interests

- **Bank:** customer PII never reaches a third-party API, a log or a disk.
- **Regulator (implicit):** demonstrable data minimisation.
- **Downstream stages:** placeholders are stable atomic tokens they treat as `OTH`.

## Preconditions

The text has been NFC-normalised (UC-01 step 4).

## Trigger

UC-01 step 5, or benchmark input preparation.

## Minimal guarantee

If masking fails for any reason, the whole request fails (500). Unmasked text is **never** passed on. **Fail closed.**

## Success guarantee

1. `masked_text` contains no substring matched by any detector.
2. `spans[]` lists every replacement: `placeholder`, `type`, `start`/`end` in the **original** text, and **no raw value**.
3. `vault` (placeholder → raw value) lives only on the in-memory `PrivacyResult` and is excluded from every serialisation path.

## Main success scenario

1. Privacy receives the NFC text.
2. Detectors run in fixed priority order: **IBAN → CARD → CNIC → PHONE → EMAIL** (most specific first, so a CNIC is never partly eaten as a phone).
   - IBAN: `PK\d{2}[A-Z]{4}\d{16}`, case-insensitive, optional single spaces every 4 characters.
   - CARD: 13–19 digits with optional spaces/hyphens, **Luhn-valid only**.
   - CNIC: `\d{5}-?\d{7}-?\d`, with digit boundaries on both sides.
   - PHONE: `(?:\+92|0092|0)3\d{2}[-\s]?\d{7}`, with digit boundaries.
   - EMAIL: pragmatic RFC 5322 subset.
3. On overlap, the detector earlier in the order wins. Matches inside an already-masked span are dropped.
4. Placeholders are numbered per type in order of first appearance. The same raw value reuses its placeholder (BR-10).
5. `masked_text` is built by right-to-left replacement. Spans are recorded against original offsets.
6. `PrivacyResult` is returned.

## Extensions

- **2a. 16-digit number fails Luhn:** not a card. It stays and is later tagged `OTH` (number).
- **2b. Phone with spaces in odd places ("0300 12 34 567"):** a digit-collapse pass matches 11-digit `03…` runs separated only by spaces/hyphens. The span covers the full original extent.
- **2c. 13-digit CNIC without hyphens:** matched only if not part of a longer digit run.
- **2d. User typed something placeholder-shaped (`<CNIC_1>`):** it is escaped to `‹CNIC_1›` before masking so no collision occurs.
- **\*a. Regex engine error:** raise `PrivacyError`. UC-01 returns 500 (fail closed).

## Special requirements

- < 1 ms for 2,000 chars. Regexes precompiled at import.
- `repr`, `str`, `model_dump()`, `asdict()` and JSON encoding of `PrivacyResult` exclude `vault`. A test asserts this.
- Exceptions raised here never include input text.

## Do / Don't for implementers

- **Do** fail closed. **Do** test with canaries (`35202-1234567-1`, `03001234567`, `PK36SCBL0000001123456702`, `4111 1111 1111 1111`, `ali@example.com`) and assert they appear nowhere downstream.
- **Don't** log matches, the vault or the input. **Don't** restore values anywhere in Farhang. Only the client may restore, in its own process.
- **Don't** add a detector without a false-positive test on 100 ordinary messages.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-02.1 | each canary alone | replaced by the correct typed placeholder | `tests/privacy/test_detectors.py` |
| AT-02.2 | `"4111111111111112"` (Luhn-invalid) | not masked | `tests/privacy/test_detectors.py` |
| AT-02.3 | same phone twice | both become `<PHONE_1>` | `tests/privacy/test_numbering.py` |
| AT-02.4 | CNIC and phone adjacent | two distinct placeholders, no overlap | `tests/privacy/test_overlap.py` |
| AT-02.5 | full `/v1/understand` with all canaries; capture logs, response, overlay, telemetry | no canary substring anywhere | `tests/privacy/test_no_leak.py` |
| AT-02.6 | `repr(result)`, `json.dumps(result.model_dump())` | no vault values | `tests/privacy/test_serialisation.py` |
| AT-02.7 | "mera number 5k hai" | no false positive | `tests/privacy/test_false_positives.py` |

## Open issues

- OI-02.1: Landline numbers (`042-…`) are not masked in v1. **Default: listed in Limitations.**
