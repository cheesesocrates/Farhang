"""Contract invariants I-1..I-10 on pipeline output (WP-00)."""

from __future__ import annotations

import pytest

MESSAGES = [
    "assalam o alaikum mere acc se 5k kat gaye easypaisa pe bheje the mila nhi",
    "card gum ho gya hai block kr do!!!",
    "kisi ne call ki bank se hon otp mang raha tha",
    "mera balance kitna hai?",
    "hahaha ok 👍🏽 thanks",
    "میرا کارڈ بلاک کر دیں",
    "user typed <CNIC_1> literally",
    "  ",
    "a/c number 35202-1234567-1 hai",
    "Café naïve ﬁ e\u0301",
]


@pytest.mark.parametrize("msg", MESSAGES)
def test_invariants(pipeline, msg):
    r = pipeline.understand(msg, "xx-mini", explain=True)
    toks, tags = r.tokens, r.lid_tags
    assert len(tags) == len(toks) and all(a.idx == b.idx for a, b in zip(tags, toks))  # I-1
    for t, g in zip(toks, tags):
        if t.cluster is not None:
            assert t.lid == "UR"  # I-2
        if t.lid != "UR":
            assert t.method in {"lower", "slang", "passthrough"}  # I-3
    for t in toks:
        assert 0 <= t.score <= 1
    d = r.route  # I-5
    if d.route == "HANDLE":
        assert d.action is not None and d.llm_payload is None
    elif d.route == "LLM":
        assert d.llm_payload is not None and d.action is None
    else:
        assert d.action is None and d.llm_payload is None
    if r.intent.urgency == "CRITICAL":
        assert d.route == "HUMAN_PRIORITY"  # I-6
    assert all(r.intent.top.confidence >= a.confidence for a in r.intent.alternatives)  # I-8
    assert r.intent.top.intent in pipeline.cfg.intents  # I-9
    for c in r.concepts:
        assert c.concept in pipeline.cfg.concepts
    for t in toks:  # I-10: token text equals masked text at its position (stub privacy is identity)
        assert t.text in r.masked_text
    assert r.timing_ms.total >= 0
    assert r.pack_version == "xx-mini@0.1"


def test_unknown_pack(pipeline):
    from farhang.errors import PackError
    with pytest.raises(PackError):
        pipeline.understand("hi", "nope")


def test_determinism(pipeline):
    a = pipeline.understand(MESSAGES[0], "xx-mini").model_dump(exclude={"message_id", "timing_ms"})
    b = pipeline.understand(MESSAGES[0], "xx-mini").model_dump(exclude={"message_id", "timing_ms"})
    assert a == b


def test_sink_failure_does_not_raise(app_config, mini_pack):
    from farhang.pipeline import Pipeline
    from farhang.types import ModelBundle

    class Boom:
        def write(self, result, region):
            raise RuntimeError("x")

    p = Pipeline(app_config, {"xx-mini": mini_pack}, ModelBundle(), sink=Boom())
    assert p.understand("hello", "xx-mini").message_id


def test_ingest_offsets():
    from farhang.ingest import prepare
    s = "e\u0301 caf\u00e9 x"
    p = prepare(s)
    assert len(p.offset_map) == len(p.text) + 1
    assert p.offset_map[-1] == len(s)
    assert p.text.startswith("\u00e9")
    assert p.offset_map[1] == 2  # char after composed é maps to original index 2


def test_token_spans_v1_1(pipeline):
    text = "card gum ho gya"
    r = pipeline.understand(text, "xx-mini")
    assert len(r.token_spans) == len(r.tokens)
    assert [text[a:b] for a, b in r.token_spans] == [t.text for t in r.tokens]
