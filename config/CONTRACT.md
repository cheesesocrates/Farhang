# CONTRACT: `config/` (shared, language-independent configuration)

## Purpose
Everything that is shared by all packs and tunable without code: concepts, intents and signatures, router settings, plus schemas validating them.

## Owners
| Path | Owner |
|---|---|
| `concepts.yaml` | WP-M1 until released, then WP-00 |
| `intents/<domain>.yaml` | WP-M1 |
| `router.yaml` | WP-M1 |
| `schemas/` | WP-00 |

τ and α are **proposed** by tuning/training scripts as files in `results/tuning/`. The owner of `router.yaml` / `intents/` applies them through a change request.

## Files
```yaml
# concepts.yaml
version: "1.0"
concepts:
  DEBITED: {gloss_en: "money deducted", gloss_ur: "paise kat gaye"}
  ...
fraud_concepts: [FRAUD_SIGNAL, UNAUTHORIZED]
fraud_pairs: [[OTP, ASKED_BY_CALLER], [PIN, ASKED_BY_CALLER], [CALLER_CLAIMS_BANK, ASKED_BY_CALLER]]
high_concepts: [LOST, FROZEN, WRONG_RECIPIENT]

# intents/banking.yaml
version: "1.0"
domain: banking
combine: {alpha: 0.6}
intents:
  transfer_failed:
    default_urgency: HIGH
    action_template: "Open transfer dispute for {amount} to {entity}; ETA 2-3 working days."
    signature:
      required: [[DEBITED, NOT_RECEIVED], [TRANSFER, NOT_RECEIVED]]
      optional: [MONEY]
  ...

# router.yaml
version: "1.0"
tau: 0.80
target_precision: 0.95
max_payload_chars: 1500
llm_system_prompt_id: "farhang-banking-v1"
```

## Must not contain
Language-specific words or spellings (they belong in `packs/`), secrets, or per-pack sections.

## Invariants
- Every concept referenced anywhere (packs, signatures) exists in `concepts.yaml`.
- All 15 DESIGN §8.1 intents exist. `out_of_scope` and the two CRITICAL intents have an empty `action_template`.
- Files validate against `schemas/*.json`. `load_config` fails fast otherwise.

## Change policy
After the feature freeze, only `tau`, `combine.alpha` and template wording may change (config fixes, DESIGN §4), each with the owner's approval.
