# Domain Model

A conceptual model of the domain, written as tables (no class diagrams). Implementation types are in `data-contracts.md`. This document says what the things **are** and how they relate.

## 1. Domain entities

| Entity | Description | Key attributes | Identity | Lifetime |
|---|---|---|---|---|
| Message | One customer text sent for understanding | original text (transient), masked text, pack, region, timestamp | `message_id` (UUIDv4) | One request. Only a masked `ResultRecord` survives |
| MaskedSpan | A PII occurrence replaced by a placeholder | type, placeholder, offsets | (message, placeholder) | Request |
| Vault | Placeholder → raw value map | (none persisted) | (message) | Request, memory only |
| Token | A unit from the shared tokenizer | index, text, offsets, kind | (message, idx) | Request |
| LanguageTag | A token's language label | lid, p, source, rule | (message, idx) | Request |
| Surface | A written form as typed | text, pack, freq, script | (pack, text) | Persistent (graph) |
| Canonical | Standard spelling of a cluster | text, pack, lid | cluster id `LID:text` | Persistent |
| Concept | Language-independent meaning | id, gloss_en, gloss_ur | `id` | Persistent, shared |
| Phrase | Multiword canonical expression | token tuple, pack | (pack, text) | Persistent |
| Intent | Business request class | id, domain, default urgency, action template, signature | `id` | Persistent, shared |
| Signature | Required/optional concept sets for an intent | required sets, optional set, weight | (intent, n) | Persistent, shared |
| Entity | Real-world bank/wallet/telco/product/place | id, type, canonical name, aliases | `type:slug` | Persistent per pack |
| LanguagePack | Data + config for one language pair | id, version, languages, scripts, hyperparameters | `id@version` | Persistent |
| IntentResult | Prediction for a message | top, alternatives, urgency, reasons | (message) | Request |
| RouteDecision | What happens next | route, reason, action/payload | (message) | Request |
| ReviewItem | A result awaiting human review | flags, top-3, status | `message_id` | In memory, capped |
| Correction | A reviewer's fix | surface, canonical or lid, intent | (message, n) | Becomes OverlayEdge(s) |
| OverlayEdge | Human-added graph edge | edge type, from, to, reviewer, ts | (pack, line) | Persistent, append-only |
| LabelledExample | Corrected intent for training | masked normalised text, intent | (pack, message_id) | Persistent, append-only |
| ResultRecord | Masked analytics record | intent, urgency, route, concepts, region, hour | `message_id` | Persistent, append-only |
| BenchmarkItem | Frozen test message | masked text, tokens | `item_id` | Immutable after freeze |
| GoldLabel | Human gold for an item | lid per token, intent, urgency, entities, writer | `item_id` | Immutable after freeze |
| Prediction | A system's labels for an item | lid, intent, urgency, route, valid | (system, item_id) | Persistent (results) |
| Score | A metric with CI | value, ci_low, ci_high | (system, metric) | Regenerated |
| TelemetryRow | One baseline request | tokens, latency, cost, provider | (run, item_id) | Persistent |

## 2. Relationships

| From | Relationship | To | Multiplicity | Notes |
|---|---|---|---|---|
| Message | has | MaskedSpan | 1 → 0..* | |
| Message | owns | Vault | 1 → 1 | composition, dies with the message |
| Message | is split into | Token | 1 → 1..* | ordered |
| Token | gets | LanguageTag | 1 → 1 | |
| Token | is an occurrence of | Surface | * → 0..1 | only if the surface exists in the pack graph |
| Surface | VARIANT_OF | Canonical | * → 0..* | usually 1. More than 1 only for human-confirmed homographs (BR-12) |
| Canonical / Phrase | EXPRESSES | Concept | * → * | weighted |
| Signature | SIGNALS | Intent | * → 1 | |
| Signature | requires / allows | Concept | * → * | |
| Surface | ALIAS_OF | Entity | * → 1 | |
| Canonical | TRANSLATES | Canonical (other pack) | * → * | optional |
| LanguagePack | contains | Surface, Canonical, Phrase, Entity aliases | 1 → * | the pack owns only the bottom layers |
| Concept, Intent, Signature | shared by | LanguagePack | * → * | never owned by a pack |
| Message | yields | IntentResult | 1 → 1 | |
| IntentResult | determines | RouteDecision | 1 → 1 | |
| Message | may create | ReviewItem | 1 → 0..1 | |
| ReviewItem | receives | Correction | 1 → 0..* | |
| Correction | produces | OverlayEdge | 1 → 1..2 | |
| Correction | may produce | LabelledExample | 1 → 0..1 | |
| Message | produces | ResultRecord | 1 → 1 | |
| BenchmarkItem | has | GoldLabel | 1 → 1 | |
| BenchmarkItem | receives | Prediction | 1 → 0..* per system | |

## 3. Layer ownership (the core idea)

| Layer | Nodes | Owned by | Changed by |
|---|---|---|---|
| 1 Surface | Surface | Pack | Seed (pack author), clustering (build_graph), humans (overlay) |
| 2 Canonical | Canonical, Phrase | Pack | Pack author, humans (`create_canonical`) |
| 3 Concept | Concept | Shared (`config/concepts.yaml`) | Integrator via change request |
| 4 Intent | Intent, Signature | Shared (`config/intents/<domain>.yaml`) | WP-M1, then Integrator |

**Design rule:** nothing in layers 3–4 may depend on a specific pack. That independence is what makes zero-label transfer possible.

## 4. Concept inventory v1 (seed for `config/concepts.yaml`)

| Concept | Gloss (EN) | Typical Urdish expressions |
|---|---|---|
| MONEY | money | paise, raqam, amount |
| BALANCE | balance | balance, baqaya |
| DEBITED | money deducted | kat gaye, cut gaye, deduct |
| NOT_RECEIVED | not received | nahi mila, mila nahi, nahi aya |
| TRANSFER | send/transfer | bheje, transfer, send kiye |
| WRONG_RECIPIENT | sent to wrong party | galat number, ghalat account |
| REFUND | money back | wapis, refund, return |
| CARD | card | card, atm card |
| LOST | lost/stolen | gum, kho gaya, chori |
| BLOCK | block/freeze action | block kar do, band kar do |
| ACCOUNT | account | account, khata |
| FROZEN | account frozen/blocked | freeze, block ho gaya, band ho gaya |
| PIN | PIN | pin, pin code |
| ACTIVATE | activate/new | activate, naya, chalu |
| OTP | one-time password | otp, code |
| NOT_ARRIVING | not arriving | nahi aa raha, nai aata |
| LOGIN | log in | login, sign in |
| APP | the app | app, application |
| BILL | utility bill | bill, bijli, gas, pani |
| PENDING | pending | pending, ruka hua |
| FEE | charge/fee | charges, fee, kate (with amount) |
| WHY | asking reason | kyun, kis cheez ke |
| STATEMENT | statement | statement, record |
| COMPLAINT | complaint | complaint, shikayat |
| STATUS | status | kya bana, status |
| HUMAN | a human agent | insaan, banda, agent |
| TALK | speak to | baat karwao, baat karni |
| FRAUD_SIGNAL | fraud indicator | fraud, dhoka, scam |
| CALLER_CLAIMS_BANK | caller claims to be bank | bank se call, bank se bol raha |
| ASKED_BY_CALLER | someone asked for credentials | mang raha, batao (with OTP/PIN) |
| UNAUTHORIZED | not done by me | maine nahi ki, mere ilawa |
| TRANSACTION | transaction | transaction, len den |

Fraud set (BR-02): `FRAUD_SIGNAL`, `UNAUTHORIZED`, pairs {`OTP`,`ASKED_BY_CALLER`}, {`PIN`,`ASKED_BY_CALLER`}, {`CALLER_CLAIMS_BANK`,`ASKED_BY_CALLER`}.

## 5. Intent signatures v1 (seed for `config/intents/banking.yaml`)

| Intent | Required (any one set) | Optional | Default urgency | Template |
|---|---|---|---|---|
| balance_inquiry | {BALANCE} | MONEY, ACCOUNT | NORMAL | "Show balance via app: Home → Balance." |
| transfer_failed | {DEBITED, NOT_RECEIVED}, {TRANSFER, NOT_RECEIVED} | MONEY | HIGH | "Open transfer dispute for {amount} to {entity}; ETA 2–3 working days." |
| card_block | {CARD, BLOCK}, {CARD, LOST} | | HIGH | "Card blocked. Visit branch or app for replacement." |
| card_activation_pin | {CARD, PIN}, {CARD, ACTIVATE} | | NORMAL | "Set PIN: app → Cards → Set PIN." |
| refund_request | {REFUND}, {WRONG_RECIPIENT} | TRANSFER, MONEY | HIGH | "Raise refund request for {amount}." |
| fraud_report | {FRAUD_SIGNAL}, {OTP, ASKED_BY_CALLER}, {CALLER_CLAIMS_BANK, ASKED_BY_CALLER} | | CRITICAL | "" |
| unauthorized_transaction | {UNAUTHORIZED} | TRANSACTION | CRITICAL | "" |
| account_blocked | {ACCOUNT, FROZEN} | WHY | HIGH | "Account verification steps: …" |
| login_otp_issue | {OTP, NOT_ARRIVING}, {LOGIN} | APP | NORMAL | "Resend OTP; check network/SIM; …" |
| bill_payment_issue | {BILL, PENDING}, {BILL} | | NORMAL | "Bill payments can take up to 24 hours to reflect." |
| charges_dispute | {FEE, WHY}, {FEE} | MONEY | NORMAL | "Charge breakdown: app → Statement." |
| statement_request | {STATEMENT} | | NORMAL | "Download statement: app → Statement → Export." |
| complaint_status | {COMPLAINT, STATUS}, {COMPLAINT} | | NORMAL | "Check complaint status: app → Help → My complaints." |
| talk_to_human | {HUMAN}, {TALK, HUMAN} | | NORMAL | "Connecting you to an agent." |
| out_of_scope | (none) | | NORMAL | "" |

Templates are placeholders for the demo bank. WP-M1 finalises the wording. Slots `{amount}` and `{entity}` are filled from entities.
