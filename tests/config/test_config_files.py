from pathlib import Path
from string import Formatter

import yaml


ROOT = Path(__file__).resolve().parents[2]
CONCEPTS_PATH = ROOT / "config" / "concepts.yaml"
INTENTS_PATH = ROOT / "config" / "intents" / "banking.yaml"
ROUTER_PATH = ROOT / "config" / "router.yaml"
EXPECTED_INTENTS = {
    "balance_inquiry",
    "transfer_failed",
    "card_block",
    "card_activation_pin",
    "refund_request",
    "fraud_report",
    "unauthorized_transaction",
    "account_blocked",
    "login_otp_issue",
    "bill_payment_issue",
    "charges_dispute",
    "statement_request",
    "complaint_status",
    "talk_to_human",
    "out_of_scope",
}
EMPTY_TEMPLATE_INTENTS = {"out_of_scope", "fraud_report", "unauthorized_transaction"}
VALID_URGENCIES = {"CRITICAL", "HIGH", "NORMAL"}
ALLOWED_SLOTS = {"amount", "entity", "date"}


def load_yaml(path):
    with path.open(encoding="utf-8") as stream:
        data = yaml.safe_load(stream)
    assert isinstance(data, dict), f"{path} must contain a mapping"
    return data


def referenced_concepts(concepts, intents):
    for group in ("fraud_concepts", "high_concepts"):
        yield from concepts[group]
    for pair in concepts["fraud_pairs"]:
        yield from pair
    for intent in intents["intents"].values():
        yield from intent["signature"]["optional"]
        for required in intent["signature"]["required"]:
            yield from required


def test_files_parse_and_have_exact_top_level_keys():
    assert set(load_yaml(CONCEPTS_PATH)) == {
        "version",
        "concepts",
        "fraud_concepts",
        "fraud_pairs",
        "high_concepts",
    }
    assert set(load_yaml(INTENTS_PATH)) == {"version", "domain", "combine", "intents"}
    assert set(load_yaml(ROUTER_PATH)) == {
        "version",
        "tau",
        "target_precision",
        "max_payload_chars",
        "llm_system_prompt_id",
    }


def test_all_design_intents_present_with_exact_structure():
    config = load_yaml(INTENTS_PATH)
    assert set(config["intents"]) == EXPECTED_INTENTS
    assert config["version"] == "1.0"
    assert config["domain"] == "banking"
    for intent_id, intent in config["intents"].items():
        assert set(intent) == {"default_urgency", "action_template", "signature"}, intent_id
        assert isinstance(intent["action_template"], str), intent_id
        assert set(intent["signature"]) == {"required", "optional"}, intent_id
        assert isinstance(intent["signature"]["required"], list), intent_id
        assert isinstance(intent["signature"]["optional"], list), intent_id
        assert all(isinstance(required, list) for required in intent["signature"]["required"]), intent_id


def test_every_referenced_concept_exists():
    concepts = load_yaml(CONCEPTS_PATH)
    intents = load_yaml(INTENTS_PATH)
    inventory = set(concepts["concepts"])
    missing = set(referenced_concepts(concepts, intents)) - inventory
    assert not missing, f"Unknown concepts: {sorted(missing)}"


def test_empty_templates_where_required():
    intents = load_yaml(INTENTS_PATH)["intents"]
    for intent_id, intent in intents.items():
        if intent_id in EMPTY_TEMPLATE_INTENTS:
            assert intent["action_template"] == "", intent_id
        else:
            assert intent["action_template"] != "", intent_id


def test_valid_urgencies_and_critical_defaults():
    intents = load_yaml(INTENTS_PATH)["intents"]
    for intent in intents.values():
        assert intent["default_urgency"] in VALID_URGENCIES
    assert intents["fraud_report"]["default_urgency"] == "CRITICAL"
    assert intents["unauthorized_transaction"]["default_urgency"] == "CRITICAL"


def test_every_concept_has_both_nonempty_glosses():
    concepts = load_yaml(CONCEPTS_PATH)
    assert concepts["version"] == "1.0"
    assert len(concepts["concepts"]) == 32
    for concept_id, glosses in concepts["concepts"].items():
        assert set(glosses) == {"gloss_en", "gloss_ur"}, concept_id
        assert all(isinstance(value, str) and value.strip() for value in glosses.values()), concept_id


def test_no_two_intents_have_an_identical_required_set():
    intents = load_yaml(INTENTS_PATH)["intents"]
    alternative_owners = {}
    complete_signatures = set()
    for intent_id, intent in intents.items():
        required_alternatives = intent["signature"]["required"]
        complete = tuple(frozenset(required) for required in required_alternatives)
        assert complete not in complete_signatures, intent_id
        complete_signatures.add(complete)
        for required in required_alternatives:
            key = frozenset(required)
            assert key not in alternative_owners, (
                f"{intent_id} and {alternative_owners[key]} share {sorted(key)}"
            )
            alternative_owners[key] = intent_id


def test_router_and_combination_defaults():
    router = load_yaml(ROUTER_PATH)
    assert router["version"] == "1.0"
    assert 0.0 < router["tau"] <= 1.0  # tuned value; see results/tuning/tau-proposal.json
    assert router["target_precision"] == 0.95
    assert router["max_payload_chars"] == 1500
    assert router["llm_system_prompt_id"] == "farhang-banking-v1"
    assert 0.0 <= load_yaml(INTENTS_PATH)["combine"]["alpha"] <= 1.0  # tuned; see alpha-proposal.json


def test_template_slots_are_supported():
    for intent_id, intent in load_yaml(INTENTS_PATH)["intents"].items():
        fields = {
            field
            for _, field, _, _ in Formatter().parse(intent["action_template"])
            if field is not None
        }
        assert fields <= ALLOWED_SLOTS, intent_id
