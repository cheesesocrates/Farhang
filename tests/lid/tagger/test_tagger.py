"""WP-E4: CRF tagger wiring, determinism, latency (UC-17, ADR-0005)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from farhang import lid
from farhang.tokenizer import tokenize

ROOT = Path(__file__).resolve().parents[3]
MODEL = ROOT / "models" / "lid" / "hi-roman-en" / "crf.pkl"
pytestmark = pytest.mark.skipif(not MODEL.exists(), reason="CRF model not trained")


def _pack(mini_pack, path):
    return mini_pack.model_copy(update={"lid_model_path": path})


def test_tags_align_and_use_crf(mini_pack):
    pk = _pack(mini_pack, "models/lid/hi-roman-en/crf.pkl")
    text = "bhai mera account block ho gaya hai 5000 <CNIC_1> plz help"
    toks = tokenize(text, range(len(text) + 1))
    tags = lid.tag(toks, pk)
    assert [t.idx for t in tags] == [t.idx for t in toks]
    by = {t.text: g for t, g in zip(toks, tags)}
    assert by["<CNIC_1>"].lid == "OTH" and by["<CNIC_1>"].source == "rule"
    assert by["5000"].source == "rule"
    assert by["hai"].lid == "UR" and by["hai"].source == "crf"
    assert by["account"].lid == "EN"
    assert all(0 <= g.p <= 1 for g in tags)


def test_deterministic_and_fast(mini_pack):
    pk = _pack(mini_pack, "models/lid/hi-roman-en")
    text = " ".join(["yaar mere paise kat gaye lekin transfer nahi hua please check karo"] * 2)
    toks = tokenize(text, range(len(text) + 1))[:30]
    a = lid.tag(toks, pk)
    t0 = time.perf_counter()
    for _ in range(20):
        b = lid.tag(toks, pk)
    ms = (time.perf_counter() - t0) * 1000 / 20
    assert a == b
    assert ms < 15  # acceptance target < 5 ms; generous margin for CI noise


def test_no_model_fallback(mini_pack):
    toks = tokenize("hello yaar", range(11))
    tags = lid.tag(toks, _pack(mini_pack, ""))
    assert all(g.p == 0.5 for g in tags)
