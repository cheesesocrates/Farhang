# UC-03: Escalate Critical Message

| Field | Value |
|---|---|
| Scope | `farhang/intent/rules.py` (urgency), `farhang/router.py` |
| Level | Subfunction (extends UC-01 after urgency assignment) |
| Primary actor | Pipeline; secondary: Human Support Desk |
| Priority | Must (never cut; CRITICAL recall is a headline metric) |
| Traces | FR-18, FR-19; NFR-05; BR-01, BR-02, BR-03; R-23, R-24; DESIGN §5.2 [6]–[7], §9.3 |
| Owning WPs | WP-M4 (urgency), WP-M5 (router), WP-M1 (fraud concept config) |

## Stakeholders and interests

- **End customer:** a fraud attempt or money leaving now reaches a human immediately.
- **Bank:** no fraud message is ever auto-handled.
- **Jury:** sees CRITICAL → HUMAN_PRIORITY live, plus the recall number.

## Extension point and condition

UC-01 step 11, after urgency assignment. Condition: urgency = `CRITICAL`.

## Preconditions

`config/concepts.yaml` defines the fraud set. `config/intents/banking.yaml` gives `fraud_report` and `unauthorized_transaction` default urgency `CRITICAL`.

## Success guarantee

- `urgency = "CRITICAL"`, `route = "HUMAN_PRIORITY"`, and `route_reason` names the triggering concept(s) or intent.
- `intent` is still reported (best guess) as context for the human agent.
- No `llm_payload` and no `action` are returned.

## Main success scenario

1. Concepts stage emits hits. Example: "koi bank se bol raha tha otp batao" → `CALLER_CLAIMS_BANK`, `OTP`, `ASKED_BY_CALLER`, `FRAUD_SIGNAL`.
2. Urgency rules run in this order:
   1. Any fraud-set concept present → `CRITICAL`, reason `concept:<ID>`.
   2. Otherwise the predicted intent's default urgency (BR-03).
   3. Otherwise high-set concepts raise `NORMAL` → `HIGH`.
3. Urgency = `CRITICAL`.
4. The router checks urgency **before** confidence and returns `HUMAN_PRIORITY` (BR-01).
5. The response includes `urgency_reasons`. The UI badge shows the word "CRITICAL", not only a colour (NFR-18).

## Extensions

- **2a. Intent `fraud_report`/`unauthorized_transaction` predicted with no fraud concept present:** urgency = intent default = `CRITICAL`. Same route.
- **2b. Classifier says `balance_inquiry` at 0.99 but a fraud concept is present:** still `CRITICAL` → `HUMAN_PRIORITY`. The classifier cannot veto (R-24).
- **2c. Negated fraud ("maine kisi ko otp nahi diya"):** v1 does **not** model negation for urgency. It stays `CRITICAL` (conservative). Listed in Limitations as a known false-positive class.
- **4a. `explain=false`:** route, urgency and `urgency_reasons` are still returned (small and safe).

## Special requirements

- CRITICAL recall is reported with CI. Every missed CRITICAL item is listed in `results/critical_misses.md` with its token-level explanation (NFR-05).
- Fraud phrase entries in every pack get a two-person check, recorded in the WP-K1/K2 handoff.

## Do / Don't

- **Do** decide urgency independently of intent confidence. **Do** keep fraud rules in config.
- **Don't** add any threshold that can lower urgency. **Don't** let an LLM decide urgency.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-03.1 | "koi bank se bol raha tha otp batao" | CRITICAL, HUMAN_PRIORITY | `tests/router/test_critical.py` |
| AT-03.2 | "maine ye transaction nahi ki" | `unauthorized_transaction`, CRITICAL, HUMAN_PRIORITY | `tests/router/test_critical.py` |
| AT-03.3 | unit: confidence 0.99 + `FRAUD_SIGNAL` | HUMAN_PRIORITY | `tests/router/test_precedence.py` |
| AT-03.4 | any CRITICAL result | `llm_payload is None` and `action is None` | `tests/router/test_critical.py` |
| AT-03.5 | property: any concept set containing `FRAUD_SIGNAL` | always CRITICAL (500 random sets) | `tests/intent/test_urgency_property.py` |
