"""WP-E5: phonetic key, lookup/inference/unknown, homograph guard, EN handling."""

from __future__ import annotations

from farhang.normalise import normalise
from farhang.normalise.phonetic import phonetic_key
from farhang.types import LidTag, PhoneticRules, Token

UR_RULES = PhoneticRules(substitutions=(("aa", "a"), ("ee", "i"), ("oo", "u"), ("ai", "e"), ("ay", "e"),
                                        ("ey", "e"), ("w", "v"), ("z", "j"), ("q", "k"), ("kh", "k"),
                                        ("gh", "g"), ("ph", "f"), ("sh", "s"), ("ch", "c"), ("th", "t"),
                                        ("dh", "d"), ("bh", "b")))


def test_phonetic_examples():
    assert phonetic_key("kiya", UR_RULES) == "ky"
    assert phonetic_key("pesay", UR_RULES) == "ps"
    assert phonetic_key("bhaiiii", PhoneticRules(substitutions=())).startswith("bh")


def _run(pack, words, lids):
    toks = [Token(idx=i, text=w, start=0, end=len(w), kind="word") for i, w in enumerate(words)]
    tags = [LidTag(idx=i, lid=l, p=0.9, source="crf") for i, l in enumerate(lids)]
    return normalise(toks, tags, pack)


def test_lookup_slang_lower_passthrough(mini_pack):
    out = _run(mini_pack, ["nhi", "plz", "Bank", "Meezan"], ["UR", "EN", "EN", "OTH"])
    assert (out[0].norm, out[0].cluster, out[0].method) == ("nahi", "UR:nahi", "lookup")
    assert (out[1].norm, out[1].method) == ("please", "slang")
    assert (out[2].norm, out[2].method) == ("bank", "lower")
    assert (out[3].norm, out[3].method) == ("Meezan", "passthrough")


def test_inference_and_unknown(mini_pack):
    pk = mini_pack.model_copy(update={"phonetic": UR_RULES, "thresholds": {"attach_threshold": 0.6}})
    out = _run(pk, ["pesay", "zzzq"], ["UR", "UR"])
    assert out[0].method == "inference" and out[0].cluster == "UR:paise"
    assert out[1].method == "unknown_variant" and out[1].cluster is None


def test_homograph_never_inferred(mini_pack):
    out = _run(mini_pack, ["main"], ["UR"])
    assert out[0].method != "inference"


def test_english_never_graph_normalised(mini_pack):
    out = _run(mini_pack, ["nhi"], ["EN"])
    assert out[0].cluster is None and out[0].method == "lower"  # ADR-0003
