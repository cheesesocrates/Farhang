# Business Rules

Domain rules that code must enforce. They are stable, independent of implementation, and referenced from use cases.

| ID | Rule | Enforced in | Source |
|---|---|---|---|
| BR-01 | A message with urgency `CRITICAL` is always routed `HUMAN_PRIORITY`, whatever the intent confidence | `farhang/router.py` | DESIGN §5.2 [7] |
| BR-02 | The presence of any concept in the fraud set (`FRAUD_SIGNAL`, `OTP` with `ASKED_BY_CALLER`, `UNAUTHORIZED`) forces urgency `CRITICAL` | `farhang/intent/rules.py` (urgency) | §5.2 [6] |
| BR-03 | Default urgency per intent follows the §8.1 table. Urgency can be raised by concepts and never lowered below the intent default | `config/intents/banking.yaml` + `intent/rules.py` | §8.1 |
| BR-04 | `HANDLE` is allowed only for intents with a non-empty `action_template` | `router.py` | §5.2 [7] |
| BR-05 | `talk_to_human` routes `HUMAN_PRIORITY` only if urgency is CRITICAL; otherwise it routes `HANDLE` with the hand-off template (it is a request, not an emergency) | `router.py` + config | §8.1 |
| BR-06 | `out_of_scope` never routes `HANDLE`. It routes `LLM` | `config/intents/banking.yaml` (empty template) | §8.1 |
| BR-07 | Amounts without a currency default to PKR | `farhang/entities.py` | §10.1 example |
| BR-08 | "k" suffix = ×1,000; "lakh" / "lac" = ×100,000; "hazar" = ×1,000; "crore" = ×10,000,000 | `packs/*/numbers.yaml` | §5.2 [4] |
| BR-09 | Relative dates resolve against the request timestamp in `Asia/Karachi` | `entities.py` | — |
| BR-10 | Placeholders are numbered per type in order of first appearance; the same raw value in one message reuses the same placeholder | `farhang/privacy.py` | §5.2 [1] |
| BR-11 | A human correction outranks seed and cluster edges for the same surface (precedence `human` > `seed` > `cluster`) | `farhang/graph/store.py` | §6.1 |
| BR-12 | A surface on the homograph list may have several `VARIANT_OF` edges only if a human adds them; clustering never creates them | `normalise/cluster.py` | §6.2.3 |
| BR-13 | Hinglish and Urdish results are reported in separate rows, never averaged together | `benchmark/analyse.py` | §3 |
| BR-14 | An item with any `IGN` gold token is still scored for intent; `IGN` tokens are excluded only from token metrics | `benchmark/referee.py` | §7.4 |
| BR-15 | A baseline reply still invalid after one correction turn counts as wrong for every metric on that item | `benchmark/run_llm.py`, `referee.py` | §9.4 |

## Concept sets referenced above

Defined authoritatively in `config/concepts.yaml` (Integrator-owned):

- **Fraud set:** `FRAUD_SIGNAL`, `UNAUTHORIZED`, and the pair `OTP` + `ASKED_BY_CALLER`.
- **High set:** `LOST`, `FROZEN`, `BLOCK` on `CARD`/`ACCOUNT`, `DEBITED` + `NOT_RECEIVED`, `WRONG_RECIPIENT`.
