"""Tests for the deterministic LID layer."""

import pytest

from farhang.graph.store import MemoryGraphStore
from farhang.lid.rules import rule_tag
from farhang.types import Token


def _token(text, kind="word", idx=7):
    return Token(idx=idx, text=text, start=0, end=len(text), kind=kind)


@pytest.mark.parametrize("kind,text", [
    ("number", "123"), ("amount", "5k"), ("url", "https://example.org"),
    ("hashtag", "#hello"), ("mention", "@person"), ("laughter", "haha"),
    ("emoji", "😀"), ("placeholder", "<CNIC_1>"), ("punct", "!"),
])
def test_convention_kinds(kind, text, mini_pack):
    tag = rule_tag(_token(text, kind), mini_pack)
    assert (tag.idx, tag.lid, tag.p, tag.source, tag.rule) == (7, "OTH", 1.0, "rule", kind)


def test_arabic_script(mini_pack):
    tag = rule_tag(_token("سلام", "arabic_script"), mini_pack)
    assert (tag.idx, tag.lid, tag.p, tag.source, tag.rule) == (7, "UR", 1.0, "rule", "script_arabic")


@pytest.mark.parametrize("surface", ["hahahaha", "hehe", "lol", "lmao", "xD"])
def test_default_laughter(surface, mini_pack):
    pack = mini_pack.model_copy(update={"laughter_patterns": ()})
    tag = rule_tag(_token(surface), pack)
    assert (tag.lid, tag.p, tag.source, tag.rule) == ("OTH", 1.0, "rule", "laughter")


def test_configured_laughter_is_full_match_and_replaces_default(mini_pack):
    pack = mini_pack.model_copy(update={"laughter_patterns": (r"giggle+",)})
    assert rule_tag(_token("GIGGLEE"), pack).rule == "laughter"
    assert rule_tag(_token("giggles"), pack) is None
    assert rule_tag(_token("lol"), pack) is None


@pytest.mark.parametrize("surface", ["hello", "main", "easypaisa", "Meezan", "lolipop"])
def test_ordinary_words_are_left_to_model(surface, mini_pack):
    assert rule_tag(_token(surface), mini_pack) is None


@pytest.mark.parametrize("label", ["UR", "EN", "OTH"])
def test_graph_override_for_word(label, mini_pack):
    graph = MemoryGraphStore(overrides={"word": label})
    pack = mini_pack.model_copy(update={"graph": graph})
    for surface in ("Word", "word"):  # store lookup is case-insensitive (WP-G1)
        tag = rule_tag(_token(surface), pack)
        assert (tag.idx, tag.lid, tag.p, tag.source, tag.rule) == (7, label, 1.0, "override", "override")
    assert rule_tag(_token("other"), pack) is None


def test_convention_rules_take_precedence_over_overrides(mini_pack):
    graph = MemoryGraphStore(overrides={"<CNIC_1>": "UR", "سلام": "EN", "haha": "EN"})
    pack = mini_pack.model_copy(update={"graph": graph})
    assert rule_tag(_token("<CNIC_1>", "placeholder"), pack).lid == "OTH"
    assert rule_tag(_token("سلام", "arabic_script"), pack).lid == "UR"
    assert rule_tag(_token("haha"), pack).rule == "laughter"
