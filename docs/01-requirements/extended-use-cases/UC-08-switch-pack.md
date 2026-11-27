# UC-08: Switch Language Pack

| Field | Value |
|---|---|
| Scope | Request `pack` field; UI Packs tab |
| Level | User goal |
| Primary actor | Demo User (UI) / Client Application (API) |
| Priority | Must (demo step 4, the generalisation proof) |
| Traces | FR-17, FR-30, FR-31, FR-33; NFR-09; R-07, R-30, R-32; DESIGN §7, §9.6, §11.3 step 4 |
| Owning WPs | WP-P2 (UI), WP-E6 (loader), WP-K2 (Hinglish pack) |

## Stakeholders and interests

- **Jury:** sees the same kind of message in Hinglish light up the **same concepts** and the right intent, with zero Hinglish intent labels.
- **Business:** confidence that new languages are cheap.

## Preconditions

`hi-roman-en` is installed and valid. The intent classifier was trained on Urdish only. Concept signatures are shared.

## Trigger

User selects `hi-roman-en` in the Packs tab (or a client sends `"pack":"hi-roman-en"`).

## Success guarantee

- All subsequent requests from that UI session use the selected pack until changed. The pack id is shown in the header at all times.
- The response `pack_version` = `hi-roman-en@<version>`.
- The Packs tab shows, side by side, the Urdish and Hinglish versions of a sample, with the shared concepts highlighted.

## Main success scenario

1. UI calls `GET /v1/packs` and lists installed packs with languages, version, and whether zero-label mode applies (`intent_labels: 0`).
2. User picks `hi-roman-en`.
3. User sends "mere account se paise kat gaye lekin mile nahi" (Hinglish spelling variant set).
4. The pipeline uses Hinglish LID, the Hinglish variant graph and gazetteer, the **shared** concepts, the Urdish-trained classifier, and the concept rules.
5. Response: concepts `DEBITED`, `NOT_RECEIVED`, `MONEY`, intent `transfer_failed`.
6. The UI labels any metric shown in this view as **"Hindi-English"** (R-07).

## Extensions

- **1a. Only one pack installed:** the Packs tab shows it and an explanation of how to add another (link to the `packs/CONTRACT.md` guide).
- **4a. Hinglish tagger missing:** pack validation fails at startup, so this case cannot occur at runtime (UC-18).
- **5a. Wrong intent:** shown honestly. The demo script uses a sample verified beforehand against the frozen Hinglish test results, but never a sample taken *from* the Hinglish test set (avoids showcasing test items).

## Do / Don't

- **Do** keep everything pack-specific in `packs/`. **Do** label Hinglish numbers "Hindi-English".
- **Don't** branch on pack id in code (R-30). **Don't** train the intent classifier on Hinglish intent labels for the zero-label claim.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-08.1 | `GET /v1/packs` | lists `ur-roman-en`, `hi-roman-en` with versions | `tests/api/test_packs.py` |
| AT-08.2 | `grep` for pack ids under `farhang/` | zero matches outside tests/docs | `tests/packs/test_no_pack_branches.py` |
| AT-08.3 | Hinglish sample | concepts ⊇ {DEBITED, NOT_RECEIVED} | `tests/pipeline/test_hinglish_golden.py` |
