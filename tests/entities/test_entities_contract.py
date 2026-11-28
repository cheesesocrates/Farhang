"""Contract, robustness and performance checks for the entities stage (WP-E7).

* ``EntityMatch`` fields follow data-contracts v1.1 (id/type/surface/token_idxs/span/value/
  currency/method/score).
* Spans are consistent with the tokens and the surface.
* The stage is pure and deterministic (R-13), reads thresholds from the pack (R-26) and has
  no pack-specific branch (R-30).
* Typical latency is well under 1 ms per message.
"""

from __future__ import annotations

import time

import pytest

from farhang.entities import resolve
from farhang.types import EntityMatch
from tests.entities.entity_fixtures import (PKT_NOW, entity_pack,  # noqa: F401
                                            norm_tokens)

MESSAGES = [
    "mere acc se 5k kat gaye easypaisa pe bheje the mila nhi",
    "habib bank ne paanch sau kat liye kal",
    "hbl se 1.5 lakh transfer kiya 3 din pehle",
    "jazzcash aur easypaisa dono try kiye 500rs",
    "PKR 2,000 rs 500 aur 8k aur 10 hazar",
    "حبیب بینک سے پیسے کٹ گئے",
    "<CARD_1> se 5k ‹PHONE_1› ko bheja",
    "aaj parson pichlay hafte",
    "",
]


@pytest.mark.parametrize("text", MESSAGES)
def test_result_is_a_list_of_entity_match(entity_pack, text):
    out = resolve(norm_tokens(text), entity_pack, PKT_NOW)
    assert isinstance(out, list)
    assert all(isinstance(e, EntityMatch) for e in out)


@pytest.mark.parametrize("text", MESSAGES)
def test_entity_fields_are_within_contract(entity_pack, text):
    for entity in resolve(norm_tokens(text), entity_pack, PKT_NOW):
        assert entity.type in {"bank", "wallet", "telco", "card_brand", "product",
                               "place", "amount", "date"}
        assert entity.method in {"exact", "fuzzy", "rule"}
        assert 0.0 <= entity.score <= 1.0
        if entity.type in {"amount", "date"}:
            assert entity.id is None
        else:
            assert entity.id is not None and ":" in entity.id
        if entity.type == "amount":
            assert isinstance(entity.value, float)
            assert entity.currency == "PKR"


@pytest.mark.parametrize("text", MESSAGES)
def test_span_matches_surface_and_tokens(entity_pack, text):
    tokens = norm_tokens(text)
    for entity in resolve(tokens, entity_pack, PKT_NOW):
        start, end = entity.span
        assert 0 <= start < end
        assert entity.surface  # never empty
        for idx in entity.token_idxs:
            assert idx in {t.idx for t in tokens}


@pytest.mark.parametrize("text", MESSAGES)
def test_token_idxs_are_sorted_and_unique(entity_pack, text):
    for entity in resolve(norm_tokens(text), entity_pack, PKT_NOW):
        assert list(entity.token_idxs) == sorted(set(entity.token_idxs))


@pytest.mark.parametrize("text", MESSAGES)
def test_resolve_is_deterministic(entity_pack, text):
    tokens = norm_tokens(text)
    first = resolve(tokens, entity_pack, PKT_NOW)
    second = resolve(tokens, entity_pack, PKT_NOW)
    assert first == second


def test_resolve_does_not_mutate_its_input(entity_pack):
    tokens = norm_tokens("hbl se 5k kal")
    snapshot = list(tokens)
    resolve(tokens, entity_pack, PKT_NOW)
    assert tokens == snapshot


def test_same_value_twice_yields_two_spans(entity_pack):
    """Each occurrence is its own match, so the UI can highlight both."""
    text = "5k aur 5k"
    amounts = [e for e in resolve(norm_tokens(text), entity_pack, PKT_NOW)
               if e.type == "amount"]
    assert [a.span for a in amounts] == [(0, 2), (7, 9)]
    assert [text[a.span[0]:a.span[1]] for a in amounts] == ["5k", "5k"]
    assert all(a.value == 5000.0 for a in amounts)


def test_pack_threshold_change_changes_fuzzy_behaviour():
    """R-26: the fuzzy threshold is read from the pack, not hard-coded."""
    from farhang.types import NumberRules
    from tests.entities.entity_fixtures import _pack

    gaz = {"easypaisa": ("wallet:easypaisa", "wallet")}
    loose = _pack("xx-loose", gaz, NumberRules(), fuzzy=0.85)
    tight = _pack("xx-tight", gaz, NumberRules(), fuzzy=0.99)
    assert resolve(norm_tokens("easypaisaa"), loose, PKT_NOW)
    assert resolve(norm_tokens("easypaisaa"), tight, PKT_NOW) == []


def test_no_pack_specific_branch_in_source():
    """R-30: no pack id string appears in entities.py."""
    from pathlib import Path

    source = (Path(__file__).resolve().parents[2] / "farhang" / "entities.py").read_text(encoding="utf-8")
    for pack_id in ("ur-roman-en", "hi-roman-en", "pa-roman-en"):
        assert pack_id not in source


def test_stage_imports_only_allowed_modules():
    """farhang/CONTRACT.md: entities imports types/packs only, never another stage."""
    import ast
    from pathlib import Path

    tree = ast.parse((Path(__file__).resolve().parents[2] / "farhang" / "entities.py")
                     .read_text(encoding="utf-8"))
    stages = {"tokenizer", "privacy", "lid", "normalise", "concepts", "intent", "router"}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("farhang"):
            parts = node.module.split(".")
            assert not (len(parts) > 1 and parts[1] in stages), node.module


def test_typical_message_is_under_one_millisecond(entity_pack):
    tokens = norm_tokens("mere acc se 5k kat gaye easypaisa pe bheje the mila nhi habib bank kal")
    resolve(tokens, entity_pack, PKT_NOW)  # warm up
    runs = 200
    start = time.perf_counter()
    for _ in range(runs):
        resolve(tokens, entity_pack, PKT_NOW)
    per_call_ms = (time.perf_counter() - start) / runs * 1000.0
    assert per_call_ms < 1.0, f"{per_call_ms:.3f} ms per call"
