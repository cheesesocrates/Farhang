# Glossary

| Term | Definition |
|---|---|
| **Roman Urdu** | Urdu written in Latin letters, with no standard spelling ("kya", "kia", "kiya") |
| **Urdish** | Code-mixed Roman Urdu and English. Pack `ur-roman-en` |
| **Hinglish** | Code-mixed romanised Hindi and English. Pack `hi-roman-en`. **Never** reported as Roman Urdu |
| **Code-mixing** | Alternating languages within one sentence |
| **Token** | One unit produced by the single shared tokenizer (`farhang/tokenizer.py`). Carries an index and character offsets |
| **LID** | Word-level language identification: each token gets `UR`, `EN` or `OTH` |
| **UR** | A token that is an Urdu word in Latin letters, in any spelling, including Persian/Arabic loanwords |
| **EN** | A token that is an English word, including inside an Urdu sentence, and English slang/abbreviations ("plz", "acc") |
| **OTH** | A policy class, not a language: names, brands, banks, products, hashtags, mentions, URLs, numbers, amounts, laughter, emoji residue, privacy placeholders |
| **IGN** | Gold-only label for tokens annotators could not agree on. Excluded from scoring; systems still label them |
| **Surface** | A written form exactly as typed ("pese", "پیسے") |
| **Canonical** | The chosen standard spelling for a cluster of surfaces ("paise") |
| **Cluster** | A set of surfaces judged to be spelling variants of the same word. Id format `<LID>:<canonical>`, e.g. `UR:nahi` |
| **Variant graph** | `VARIANT_OF` edges from Surface to Canonical, per pack |
| **Phonetic key** | A deliberately lossy key (e.g. "kiya" → "ky") used to find candidate clusters for an unseen surface |
| **Homograph** | A surface that must never merge across meanings ("main", "se", "par"). Listed in `homographs.txt` |
| **Concept** | A language-independent meaning node (`MONEY`, `DEBITED`, `NOT_RECEIVED`, `FRAUD_SIGNAL` …). Shared by all packs |
| **Phrase** | A multiword canonical expression mapped to concepts ("kat gaye" → `DEBITED`). Matched longest-first |
| **Signature** | The set of required and optional concepts that signal an intent (`DEBITED + NOT_RECEIVED` → `transfer_failed`) |
| **Intent** | A business request class. 15 in the banking domain (`DESIGN.md` §8.1) |
| **Urgency** | `CRITICAL` (fraud / money leaving now), `HIGH` (money lost, account blocked), `NORMAL` |
| **Route** | Router decision: `HANDLE` (templated, no LLM), `LLM` (compact masked payload), `HUMAN_PRIORITY` |
| **τ (tau)** | Calibrated-confidence threshold for `HANDLE`, chosen on dev to hit a precision target. It is configuration |
| **Calibration** | Temperature scaling of classifier logits so that confidence ≈ empirical accuracy |
| **Action template** | One-line templated action for an intent when routed `HANDLE` |
| **Placeholder** | Typed mask token replacing PII: `<CNIC_1>`, `<PHONE_1>`, `<IBAN_1>`, `<CARD_1>`, `<EMAIL_1>` |
| **Vault** | The request-scoped placeholder → raw value map. Never logged, never serialised, discarded with the request |
| **Language pack** | Data and configuration for one language pair (`packs/<pack_id>/`). Owns only the Surface and Canonical layers |
| **Gazetteer** | Pack list of surface forms → entity ids (banks, wallets, telcos, places) |
| **Learning loop** | Reviewer corrections that write graph edges live and append labelled examples |
| **Overlay** | Append-only JSONL file of human-added graph edges per pack, applied on top of the built graph |
| **Frozen benchmark** | `benchmark/v1/`: items, gold and a SHA-256 digest. The referee refuses to score a changed benchmark |
| **Referee** | `benchmark/referee.py`, stdlib-only scorer. The only source of reported numbers |
| **Baseline** | A prompted LLM labelling the same benchmark under the fairness protocol (`DESIGN.md` §9.4) |
| **Probe** | Preflight check of a baseline model: structured outputs, reasoning-off, price |
| **Zero-label transfer** | Intent prediction in a new pack with zero intent training examples in that language |
| **WP** | Work package: a unit of agent work with an exclusive write set |
| **Write set** | The paths a WP may create, edit or delete |
| **Integrator** | WP-00 role: owns shared files and merges WPs. The owner or an agent the owner designates |
| **Owner** | The repository owner. Final authority. Their git identity is the only commit identity |
| **Claim** | `.agents/claims/<WP-ID>.md`. Marks a WP as taken |
| **Handoff** | `.agents/handoffs/<WP-ID>.md`. What was done, how it was tested, what is open |
| **Change request** | `.agents/requests/*.md`. A proposal to change a file outside your write set |
