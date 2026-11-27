# UC-16: Collect and Annotate Messages

| Field | Value |
|---|---|
| Scope | `data/guidelines.md`, `data/human/`, `data/splits/`, `data/annotate.py` |
| Level | User goal |
| Primary actor | Annotator; supporting: volunteers (writers) |
| Priority | Must (the test set is never cut) |
| Traces | FR-44, FR-45; R-03, R-04, R-05; DESIGN §7.4, §8.1–§8.4 |
| Owning WPs | WP-D1 (guidelines), WP-D2 (Urdish collection), WP-D6 (Hinglish), WP-D7 (splits) |

## Stakeholders and interests

- **Writers:** contribute anonymously. Their own personal data never goes in a message.
- **Evaluator:** clean, policy-consistent gold labels.

## Preconditions

`data/guidelines.md` is written **first** (DESIGN §7.4), including OTH policy and hard cases with examples.

## Trigger

The data lead starts collection (target 300–500 Urdish messages, 100–200 Hinglish).

## Success guarantee

1. `data/human/ur/messages.jsonl`: `{msg_id, writer_id, text, intent, urgency, source:"human", collected_at, prompt_card_id}`.
2. `data/human/ur/lid_gold.jsonl`: `{msg_id, tokens:[...], lid:[...], annotator_id}` (tokens from the shared tokenizer on masked text). 20% double-annotated, `annotator_id` per pass.
3. `data/splits/ur.json`: `{writer_id: "train"|"dev"|"test"}`, and template groups.
4. No real PII. Writers are told to use fake numbers. Any real-looking PII is replaced with the canonical fake canaries during cleaning.

## Main success scenario

1. Data lead publishes a form (e.g. Google Form / WhatsApp prompt cards). Each prompt card describes a **situation** (e.g. "you sent money to a friend, it was deducted, they didn't get it"), never example wording.
2. Writers type in their own style. The writer id is a random code, not a name.
3. Data lead exports the responses to `data/human/raw/` (git-ignored), then runs `data/clean.py`: trims, deduplicates per writer, replaces real-looking PII, assigns `msg_id`.
4. Annotator assigns intent + urgency per guidelines, using `data/annotate.py` (CLI) or a sheet.
5. LID: `data/annotate.py prelabel` applies rules + seed lexicon. Annotators correct token labels.
6. A second annotator labels a 20% random sample independently.
7. WP-D7 runs `data/splits.py`: assigns writers to splits (target test ≈ 50% of writers for a small set, stratified by intent coverage), removes exact duplicates across splits and flags near duplicates.

## Extensions

- **1a. Too few writers by 05:00:** the team members write too, each with their own `writer_id`. Writer count is reported.
- **2a. A writer copies an LLM output:** messages that the reviewer judges generated are dropped (keep a `dropped.jsonl` with reason).
- **4a. Intent ambiguous:** pick per guidelines' tie-break list. If still unclear, `out_of_scope` with note `ambiguous`.
- **6a. Disagreement on a token:** after discussion, if still no agreement → `IGN`.

## Do / Don't

- **Do** write guidelines before labelling. **Do** record writer ids.
- **Don't** show writers example messages from the intent table (they will copy them). **Don't** commit raw form exports with names or phone numbers.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-16.1 | `messages.jsonl` | every record has `writer_id`, `source=="human"` | `tests/data/test_human_schema.py` |
| AT-16.2 | splits | no writer in two splits; no exact dup across splits | `tests/data/test_splits.py` |
