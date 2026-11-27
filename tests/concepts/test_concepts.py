"""WP-M2: longest-first concept matching (FR-15)."""

from __future__ import annotations

import time

from farhang.concepts import extract
from farhang.graph.store import MemoryGraphStore
from farhang.types import NormToken


def _toks(words, lids=None):
    lids = lids or ["UR"] * len(words)
    return [NormToken(idx=i, text=w, lid=l, norm=w, method="passthrough" if l != "UR" else "lookup")
            for i, (w, l) in enumerate(zip(words, lids))]


def _pack(mini_pack, expresses):
    return mini_pack.model_copy(update={"graph": MemoryGraphStore(expresses=expresses)})


def test_longest_first_and_no_double_count(mini_pack, app_config):
    pk = _pack(mini_pack, {"kat": [("DEBITED", 0.5, "seed")], "kat gaye": [("DEBITED", 0.9, "seed")]})
    hits = extract(_toks(["paise", "kat", "gaye"]), pk, app_config)
    assert [(h.phrase, h.token_idxs) for h in hits] == [("kat gaye", (1, 2))]


def test_multi_concept_and_unknown_skipped(mini_pack, app_config):
    pk = _pack(mini_pack, {"otp mang raha": [("OTP", 1.0, "seed"), ("ASKED_BY_CALLER", 1.0, "seed"),
                                             ("NOPE", 1.0, "seed")]})
    hits = extract(_toks(["otp", "mang", "raha", "tha"]), pk, app_config)
    assert sorted(h.concept for h in hits) == ["ASKED_BY_CALLER", "OTP"]
    assert all(h.token_idxs == (0, 1, 2) for h in hits)


def test_gap_token_allowed_once(mini_pack, app_config):
    pk = _pack(mini_pack, {"mila nahi": [("NOT_RECEIVED", 0.95, "seed")]})
    hits = extract(_toks(["mila", "se", "nahi"]), pk, app_config)  # "se" is a mini_pack homograph
    assert hits and hits[0].token_idxs == (0, 2)
    assert not extract(_toks(["mila", "x", "y", "nahi"]), pk, app_config)


def test_empty_and_deterministic_and_fast(mini_pack, app_config):
    assert extract([], mini_pack, app_config) == []
    toks = _toks(("paise kat gaye mila nahi " * 6).split())
    a = extract(toks, mini_pack, app_config)
    t0 = time.perf_counter()
    for _ in range(50):
        b = extract(toks, mini_pack, app_config)
    assert a == b and (time.perf_counter() - t0) / 50 < 0.005
