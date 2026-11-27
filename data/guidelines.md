Status: draft, awaiting owner sign-off

# Farhang annotation guidelines

**Labelling must not start until the owner signs off this policy.** Applies to Urdish token LID and message labels. All messages in this file are **illustrative, not data**: never copy them into `data/human/` or `benchmark/`.

## 1. Annotation setup

- Assign exactly one primary **intent** and one **urgency** per message; assign one token LID per tokenizer token.
- Token LID gold is `UR | EN | OTH | IGN`; system output is only `UR | EN | OTH`.
- Run privacy masking first, then the shared tokenizer once on the masked text. Never retokenize, split punctuation yourself, correct spelling, lower-case stored tokens, reorder tokens, or unmask PII.
- Label the token's function **in this sentence**, not its etymology, dictionary language, capitalisation, or most common use. `OTH` is a policy class, not a language.
- Keep a note for uncertainty and hard cases. Difficulty alone never justifies `IGN`.

## 2. Token LID decision procedure

Ask these questions **in order**. Stop at the first yes.

| # | Question | Label |
|---|---|---|
| 1 | Is it a privacy placeholder, number/amount/date, URL or URL piece, hashtag, mention, laughter, emoji/emoticon residue, or punctuation? | **OTH** |
| 2 | Is it an Arabic-script token? | **UR** (deterministic rule) |
| 3 | Is it a personal/place name, or all or part of a recognised bank, brand, wallet, telco, or product name? | **OTH** (`Meezan Bank` → `OTH OTH`) |
| 4 | Is it functioning as an English word here, including absorbed banking loanwords, slang, and English abbreviations (`bank`, `card`, `mobile`, `app`, `ok`, `plz`, `acc`, `a/c`, `OTP`, `PIN`)? | **EN** |
| 5 | Is it an Urdu word in Latin letters, in any spelling, including Persian/Arabic loanwords and dropped/added vowels? | **UR** |
| 6 | Is it a single letter or fragment that functions as an English word/abbreviation? If it is only an orphan typo, residual character, or unreadable fragment, without enough context to be a word? | **EN** if a word; otherwise **OTH** |

If two readings genuinely remain after applying all questions, provisionally choose the better-supported one and flag it for double annotation/adjudication. Only unresolved adjudicated tokens become `IGN` (§6).

**Homographs:** use surrounding syntax and meaning. Do not let a seed lexicon or the most frequent sense override context. LID disagreement does not permit merging homograph senses during normalisation.

## 3. Worked token examples

`Hard = yes` marks a genuine policy/context trap and records the decision; it does **not** mean `IGN`. Every target is shown in backticks and labelled in its displayed context.

| # | Illustrative context; target | LID | Why / decision | Hard? |
|---:|---|---|---|---|
| 1 | `main` ne abhi transfer kiya | UR | Urdu “I”, not English “main”. | yes |
| 2 | open the `main` account screen | EN | English adjective modifying “account screen”. | yes |
| 3 | account `me` kitne paise hain | UR | Roman Urdu “in”, a spelling of *mein*. | yes |
| 4 | please call `me` after verification | EN | English object pronoun. | yes |
| 5 | main `to` app use kar raha tha | UR | Urdu discourse particle *تو*. | yes |
| 6 | go `to` the cards menu | EN | English preposition. | yes |
| 7 | `is` account ka balance batao | UR | Roman Urdu *اس*, “this account”. | yes |
| 8 | what `is` my available balance | EN | English copula. | yes |
| 9 | ye `hi` transaction maine nahi ki | UR | Urdu emphatic *ہی*, “this very transaction”. | yes |
| 10 | `hi` mera balance check karna hai | EN | English greeting, not Urdu *ہی*. | yes |
| 11 | bank `se` call aayi thi | UR | Urdu postposition “from”. | yes |
| 12 | card `par` charges kyun lage | UR | Urdu postposition “on”. | yes |
| 13 | balance `pr` check kar do | UR | Natural Urdu abbreviation of *par*. | yes |
| 14 | account block `ho` gaya hai | UR | Urdu auxiliary/participle *ہو*. | yes |
| 15 | refund mil gaya `ho ho ho` | OTH | Laughter sequence, not the Urdu auxiliary. | yes |
| 16 | OTP `na` aaye to resend karo | UR | Urdu negation *نہ*. | yes |
| 17 | `bank` se call aayi | EN | Generic absorbed English loanword; not a bank name. | no |
| 18 | mera `card` gum ho gaya | EN | Generic absorbed English loanword. | no |
| 19 | `mobile` number update karna hai | EN | Generic English word inside Urdu syntax. | no |
| 20 | `app` login nahi ho rahi | EN | Generic English loanword. | no |
| 21 | `ok` main statement bhej deta hoon | EN | English acknowledgement/loanword; not Urdu. | yes |
| 22 | this is `a` card charge | EN | Standalone English indefinite article. | yes |
| 23 | choose option `b` for balance | OTH | Menu symbol/option label, not an English word or abbreviation. | yes |
| 24 | balance check karna tha `p` | OTH | Orphan residue with no defensible word meaning. | yes |
| 25 | mere `a/c` se paisay kat gaye | EN | English abbreviation for “account”. | no |
| 26 | `Meezan` se call aayi | OTH | Bank/brand name overrides any ordinary-word reading. | yes |
| 27 | Meezan `Bank` ka app | OTH | Component of the multiword proper name *Meezan Bank*. | yes |
| 28 | `Easypaisa` par transfer pending hai | OTH | Wallet brand. | no |
| 29 | `JazzCash` account ka balance | OTH | Wallet brand. | no |
| 30 | `HBL` ka card activate karna hai | OTH | Bank initialism/brand, not a generic English word. | no |
| 31 | payee ka naam `Sara` tha | OTH | Personal name; illustration only, not contributor data. | no |
| 32 | transfer fail `hahaha` | OTH | Deterministic laughter. | no |
| 33 | phir se OTP maanga `lol` | OTH | Deterministic laughter. | no |
| 34 | balance dekh kar `😂` | OTH | Emoji. | no |
| 35 | done `:-)` | OTH | Emoticon residue. | no |
| 36 | account se `5k` kat gaye | OTH | Atomic amount token; value resolution is downstream. | no |
| 37 | sirf `500rs` ka transfer tha | OTH | Atomic number+unit amount token. | no |
| 38 | fee `1,500` lagi | OTH | Number with comma remains one token. | no |
| 39 | statement `2026` tak chahiye | OTH | Number/date token. | no |
| 40 | `5` hazar wapis chahiye | OTH | Numeric component is OTH even with an Urdu unit. | no |
| 41 | 5 `hazar` wapis chahiye | UR | Spelled-out Urdu amount unit remains an Urdu word. | no |
| 42 | meri CNIC `<CNIC_1>` hai | OTH | Privacy placeholder, always deterministic OTH. | no |
| 43 | call `<PHONE_1>` par karo | OTH | Privacy placeholder; *par* is separately UR. | no |
| 44 | email `<EMAIL_1>` hai | OTH | Privacy placeholder type does not change the label. | no |
| 45 | `#urgent` refund kab aayega | OTH | Hashtag marker and text form one OTH token. | no |
| 46 | `@support` balance issue hai | OTH | Mention, not an English or Urdu word. | no |
| 47 | `hbl.com` par status dekha | OTH | URL/URL piece; also a named service location. | no |
| 48 | `پیسے` wapis chahiye | UR | Arabic-script token takes the deterministic UR rule. | no |
| 49 | `mera` balance kitna hai | UR | Urdu possessive pronoun. | no |
| 50 | OTP `nhi` aa raha | UR | Urdu negation despite nonstandard spelling. | no |
| 51 | `paisay` kat gaye | UR | Urdu word with common vowel spelling. | no |
| 52 | amount `kat` gaya | UR | Urdu root expressing deduction. | no |
| 53 | paisay kat `gaye` hain | UR | Urdu auxiliary in context. | no |
| 54 | paise `wapis` chahiye | UR | Urdu adverb meaning “back”. | no |
| 55 | refund `chahiye` | UR | Urdu desired/required construction. | no |
| 56 | ye fee `kyun` lagi | UR | Urdu question word. | no |
| 57 | `plz` card block kar do | EN | English slang abbreviation for “please”. | no |
| 58 | mere `acc` ka balance | EN | English slang abbreviation for “account”. | no |
| 59 | `OTP` nahi aa raha | EN | Generic English banking acronym; not a named entity. | no |
| 60 | card ka `PIN` reset karna hai | EN | Generic English banking acronym. | no |
| 61 | `refund` kab milega | EN | English banking word inside Urdu syntax. | no |
| 62 | `msg` receive nahi hua | EN | English slang abbreviation for “message”. | no |

## 4. Intent labelling

**Every example below is illustrative, not data.** These examples explain labels only; do not show them to volunteer writers and never place them in training, human collections, or the benchmark. Choose the customer's primary requested outcome, not merely a salient noun.

| Intent | One-line definition / default urgency | Two illustrative, not-data messages |
|---|---|---|
| `balance_inquiry` | Asks for current account/wallet balance; **NORMAL** | “mera available balance kitna hai”<br>“account me abhi kitne paise hain” |
| `transfer_failed` | A person/wallet/bank transfer failed, is pending, or was deducted but not received; **HIGH** | “paisay kat gaye lekin dost ko nahi mile”<br>“transfer abhi tak pending dikha raha hai” |
| `card_block` | Customer wants a card blocked, commonly after loss/theft; **HIGH** | “mera card kho gaya band kar do”<br>“ATM card chori ho gaya block karo” |
| `card_activation_pin` | Customer wants to activate a card or set/reset its card PIN; **NORMAL** | “naye card ka PIN kaise set hota hai”<br>“naya debit card activate karwana hai” |
| `refund_request` | Customer wants an authorised payment reversed/returned, including wrong-recipient transfers; **HIGH** | “ghalt number par paise chale gaye wapis chahiye”<br>“merchant ne cancel kar diya refund kab aayega” |
| `fraud_report` | Reports a scam/suspicious contact or credential solicitation without a specific unauthorised transaction; **CRITICAL** | “bank se keh kar caller OTP maang raha tha”<br>“mere sath online fraud ki koshish hui” |
| `unauthorized_transaction` | Customer denies making or approving a specific account/card transaction; **CRITICAL** | “ye 5k ki transaction maine nahi ki”<br>“mere card se unknown payment hui maine approve nahi ki” |
| `account_blocked` | Account/wallet is frozen, blocked, or restricted by the provider; **HIGH** | “account freeze ho gaya kyun”<br>“wallet band ho gaya kaise khulwayen” |
| `login_otp_issue` | Customer cannot log in or does not receive their requested login OTP; **NORMAL** | “app me login nahi ho raha”<br>“login OTP nahi aa raha resend karo” |
| `bill_payment_issue` | A utility/mobile bill payment failed, is pending, or is not reflected; **NORMAL** | “bijli ka bill pay kiya abhi pending hai”<br>“mobile bill ka payment account me show nahi hua” |
| `charges_dispute` | Questions or disputes a fee/charge, its reason, or its amount; **NORMAL** | “ye 150 rs service charges kis liye kate”<br>“card annual fee zyada lag gayi hai” |
| `statement_request` | Requests an account/card transaction statement or history document; **NORMAL** | “pichlay teen mahine ki statement chahiye”<br>“last month ka account statement email kar do” |
| `complaint_status` | Checks progress/result of an already registered complaint; **NORMAL** | “meri complaint ka status kya hai”<br>“kal wali complaint ka ab tak kya bana” |
| `talk_to_human` | Primarily asks to speak with an agent/person; **NORMAL** | “kisi insan se baat karwa do”<br>“agent se connect kar do please” |
| `out_of_scope` | No supported banking/wallet intent above, or still ambiguous after tie-breaks; **NORMAL** | “aaj weather kaisa rahega”<br>“new car loan ki details chahiye” |

### Intent tie-breaks, in order

| Tie | Decision |
|---|---|
| Any safety case vs another intent | If a specific transaction is denied, choose `unauthorized_transaction`; otherwise explicit scam/credential solicitation is `fraud_report`. Preserve **CRITICAL** regardless of any polite wording or human-handoff request. |
| `fraud_report` vs `unauthorized_transaction` | A concrete pending/posted transaction the customer says they did not make → `unauthorized_transaction`. A call/text/link, impersonation, or OTP/PIN request with no specific denied transaction → `fraud_report`. Both present → `unauthorized_transaction`. |
| `refund_request` vs `transfer_failed` | Explicit return/reversal request, or money sent to the wrong recipient → `refund_request`. Failed/pending/deducted-but-not-received transfer without a return/reversal request → `transfer_failed`. “kat gaye, mila nahi, wapis chahiye” includes an explicit return request → `refund_request`. |
| Either vs `charges_dispute` | A known bank/card/service fee being queried or disputed → `charges_dispute`. A transfer/payment needing return → `refund_request` or `transfer_failed`. If the customer denies authorising the charge entirely → `unauthorized_transaction`, never `charges_dispute`. |
| `card_block` vs `account_blocked` | Customer requests card blocking (often lost/stolen) → `card_block`. Provider has frozen/blocked/restricted the whole account/wallet → `account_blocked`. A denied transaction plus “block card” → `unauthorized_transaction` as primary. |
| `login_otp_issue` vs fraud | Own login OTP not arriving or app login failing → `login_otp_issue`. Someone else asks the customer to disclose OTP/PIN or claims to be the bank → `fraud_report`; a specific denied transaction → `unauthorized_transaction`. |
| `transfer_failed` vs `bill_payment_issue` | Utility/mobile bill pending, failed, or not reflected → `bill_payment_issue`, even if money was deducted. Person-to-person/bank/wallet transfer → `transfer_failed`. |
| `balance_inquiry` vs `statement_request` | Current available amount → `balance_inquiry`; dated/list/exported transaction history → `statement_request`. |
| `complaint_status` vs original issue | Tracking an existing complaint → `complaint_status`; first report/request to fix an issue → the underlying intent. |
| `talk_to_human` vs underlying issue | Pure agent request → `talk_to_human`. If the safety tie applies, keep the safety intent. Otherwise, when there is one clear substantive request plus incidental “agent se…” use the substantive intent. |
| `card_activation_pin` vs `login_otp_issue` | Physical/virtual card activation or card PIN → `card_activation_pin`; app credentials/login OTP → `login_otp_issue`. |
| Still more than one intent | Prefer the specific requested outcome over background detail; then the final explicit ask. If neither gives one defensible label, use `out_of_scope` and note `ambiguous`. Do not create `IGN` for intent or urgency. |

`out_of_scope` covers unrelated requests, unsupported banking products/actions, pure greetings/thanks, and messages too ambiguous for any supported intent. Do **not** use it merely because text is short, misspelled, emotional, code-mixed, or names a bank. Its default is NORMAL, but fraud evidence still forces CRITICAL.

## 5. Urgency labelling

First choose intent, then start with its default in §4. **Raise urgency for evidence; never lower the intent default (BR-03).** Tone, ALL CAPS, abuse, or “urgent” alone do not raise it. Annotators do not assign routing; the router maps CRITICAL to `HUMAN_PRIORITY` (BR-01).

| Final urgency | Rule |
|---|---|
| **CRITICAL** | Any `FRAUD_SIGNAL` or `UNAUTHORIZED` concept → CRITICAL. Also any pair `OTP` + `ASKED_BY_CALLER`, `PIN` + `ASKED_BY_CALLER`, or `CALLER_CLAIMS_BANK` + `ASKED_BY_CALLER` → CRITICAL. Applies to every intent, even `talk_to_human`/`out_of_scope`, and regardless of confidence (BR-02). |
| **HIGH** | If not CRITICAL: any default-HIGH intent; `LOST`, `FROZEN`, `WRONG_RECIPIENT`, `BLOCK` on `CARD`/`ACCOUNT`, or `DEBITED` + `NOT_RECEIVED`. This covers money lost/missing and card/account blocking. |
| **NORMAL** | Everything else, including ordinary login/OTP trouble, balance/statement requests, fee questions, and a pure `talk_to_human` request (BR-05). |

Checks before saving:

- “OTP nahi aa raha” is **NORMAL**; “caller ne OTP maanga” is **CRITICAL**.
- “maine transaction nahi ki” is **CRITICAL**, even if the customer asks only for a refund or card block.
- Lost card, wrong recipient, deducted-but-not-received transfer, and frozen account are at least **HIGH**.
- Never downgrade fraud because the amount is small, the message is calm, or the classifier/annotator is uncertain.

## 6. Double annotation and adjudication

1. After masking/tokenization, select a **seeded random 20% of each pack's messages** (round up), spread across writers; do not cherry-pick. Record sample ids, seed, annotator ids, and timestamps.
2. Two annotators independently label intent, urgency, and every token in the sample. Neither sees the other's labels, pre-label discussion, or gold. They choose a best LID and use an uncertainty flag; neither assigns `IGN` unilaterally.
3. Preserve those two independent passes. Compute raw agreement and **Cohen's κ = (pₒ − pₑ) / (1 − pₑ)** for token LID (3 nominal labels), intent, and urgency separately. For κ, `pₒ` is the observed agreement fraction and `pₑ` is expected agreement from the two annotators' label marginals. Use message counts for message labels and token counts for LID.
4. Calculate κ **before** adjudication and retain initial labels for later-`IGN` tokens in the κ calculation; otherwise difficult disagreements disappear and inflate agreement. Report sample size, raw agreement, κ, and counts of each final `IGN`; do not invent a target κ threshold.
5. Reconcile disagreements using these rules, with the data lead as tie-breaker if needed. Intent unresolved after tie-breaks → `out_of_scope` + `ambiguous` note. Recompute urgency from the resolved intent and concept evidence using §5; never choose an unsupported higher level or compromise on a downgrade.
6. Only a token with **no agreement after adjudication** gets final gold `IGN`. Ordinary first-pass disagreement, hard homographs, unknown spellings, and model disagreement are not enough. Keep an adjudication note.
7. `IGN` is gold-only. Systems must still output `UR`, `EN`, or `OTH` at that exact token position. Exclude `IGN` only from token LID metrics; the message remains scored for intent and urgency (BR-14, DESIGN §9.1).

## 7. Instructions for human message writers

- Write each response yourself in your natural style, as one customer message for the situation on the prompt card. Do not copy or paraphrase AI output, these illustrations, another volunteer, a real customer chat, or a template. Do not use AI to “improve” it.
- Prompt cards describe situations only, never wording. Submit **one message per prompt**, with no intent/urgency labels or explanations attached.
- Never include real PII: not yours, a friend's, a customer's, or a random plausible number. Do not enter personal names. If a situation needs a value, use only the exact fake canary below; do not invent substitutes.

| Type | Only permitted fake canary |
|---|---|
| CNIC | `35202-1234567-1` |
| Pakistani mobile | `03001234567` |
| IBAN | `PK36SCBL0000001123456702` |
| Luhn-valid card | `4111 1111 1111 1111` |
| Email | `ali@example.com` |

- Do not add PII merely because a canary exists. Repeat the same canary only when the situation naturally needs repetition; cleaning/masking will assign placeholders.
- Vary length and situation naturally. Use your normal Roman Urdu/English mix. Natural typos, abbreviations, casing, slang, and emoji are acceptable; do not manufacture errors or meet a typo quota.
- Use the assigned random `writer_id`, never a name, email, or phone as an identifier. Raw form exports stay git-ignored; only cleaned records may proceed.
- A reviewer drops suspected generated/copied messages with a reason. Test-set records must remain genuinely human-written with a writer id (R-03); illustrative or synthetic text never enters `benchmark/`.

## 8. Final annotator check

- Token strings, order, and count exactly match the shared tokenizer output on masked text.
- Every token has one gold LID; `IGN` only follows failed adjudication.
- Exactly one of the 15 intents and one urgency is saved; defaults were raised, never lowered.
- Any fraud evidence is CRITICAL; ambiguous intent follows the tie-breaks before `out_of_scope`.
- No real PII, copied illustration, synthetic message, or missing writer id entered the human dataset.
