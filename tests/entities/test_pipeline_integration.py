"""End-to-end checks through the real pipeline with the entities stage active.

The golden message from UC-01 / AT-01.1 must carry the wallet and the amount with the exact
value. Other stages are still stubs on this branch, so only the entity fields are asserted
here; the intent and urgency assertions belong to the WPs that own those stages.
"""

from __future__ import annotations

from datetime import datetime

from farhang.types import NormToken
from tests.entities.entity_fixtures import PKT_NOW


def test_AT_01_1_entities_in_pipeline_output(pipeline):
    text = "mere acc se 5k kat gaye easypaisa pe bheje the mila nhi"
    result = pipeline.understand(text, "xx-mini", now=PKT_NOW)
    ids = [e.id for e in result.entities if e.id]
    amounts = [e.value for e in result.entities if e.type == "amount"]
    assert "wallet:easypaisa" in ids
    assert 5000.0 in amounts


def test_pipeline_entities_keep_original_offsets(pipeline):
    text = "easypaisa pe 5k"
    result = pipeline.understand(text, "xx-mini", now=PKT_NOW)
    wallet = next(e for e in result.entities if e.id == "wallet:easypaisa")
    assert text[wallet.span[0]:wallet.span[1]] == "easypaisa"


def test_resolve_uses_token_offsets_when_normtoken_provides_them():
    """Forward path for change request 20261128-1200-WP-E7-normtoken-offsets.

    If ``NormToken`` gains ``start``/``end``, spans must come from them directly. This test
    builds such objects through a stand-in model rather than editing the contract type.
    """
    from farhang.entities import resolve
    from tests.entities.entity_fixtures import _pack
    from farhang.types import NumberRules

    class OffsetToken(NormToken):
        start: int
        end: int

    pack = _pack("xx-off", {}, NumberRules(multipliers={"k": 1000}))
    tokens = [OffsetToken(idx=0, text="5k", lid="OTH", norm="5k", method="passthrough",
                          start=40, end=42)]
    match = resolve(tokens, pack, datetime(2026, 11, 28, 12, 0))[0]
    assert match.span == (40, 42)
    assert match.surface == "5k"
    assert match.value == 5000.0
