"""Contract type behaviour (WP-00)."""

from __future__ import annotations

import pydantic
import pytest

from farhang.types import CONTRACT_VERSION, LidTag, PrivacyResult, RouteDecision


def test_version():
    assert CONTRACT_VERSION == "1.2"


def test_vault_never_serialised():
    r = PrivacyResult(masked_text="<CNIC_1>", spans=(), offset_map=(0,) * 9, vault={"<CNIC_1>": "35202-1234567-1"})
    assert "35202" not in repr(r)
    assert "35202" not in r.model_dump_json()
    assert "vault" not in r.model_dump()
    assert r.vault["<CNIC_1>"] == "35202-1234567-1"


def test_frozen_and_forbid():
    t = LidTag(idx=0, lid="UR", p=0.9, source="crf")
    with pytest.raises(pydantic.ValidationError):
        t.p = 0.1  # type: ignore[misc]
    with pytest.raises(pydantic.ValidationError):
        LidTag(idx=0, lid="UR", p=0.9, source="crf", extra=1)  # type: ignore[call-arg]
    with pytest.raises(pydantic.ValidationError):
        LidTag(idx=0, lid="XX", p=0.9, source="crf")  # type: ignore[arg-type]


def test_route_decision_shapes():
    assert RouteDecision(route="HUMAN_PRIORITY", reason="critical").action is None
