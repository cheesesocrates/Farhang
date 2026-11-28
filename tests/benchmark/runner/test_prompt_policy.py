"""The snapshot prompt must not drift from the shared intent list (R-26, R-32).

The canonical intent ids live in ``config/intents/banking.yaml`` (WP-M1). The baseline prompt
is a snapshot because it must not import the YAML loader (stdlib only, R-53), so this test
pins the snapshot to the shared configuration.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from benchmark import prompt

ROOT = Path(__file__).resolve().parents[3]
INTENTS_YAML = ROOT / "config" / "intents" / "banking.yaml"


def test_prompt_intent_ids_match_shared_config() -> None:
    yaml = pytest.importorskip("yaml")
    document = yaml.safe_load(INTENTS_YAML.read_text(encoding="utf-8"))
    configured = set(document["intents"])
    assert set(prompt.INTENT_IDS) == configured


def test_prompt_urgency_labels_match_contract() -> None:
    from farhang.types import Urgency

    assert set(prompt.URGENCY_LABELS) == set(Urgency.__args__)


def test_prompt_lid_labels_match_contract() -> None:
    from farhang.types import Lid

    assert set(prompt.LID_LABELS) == set(Lid.__args__)


def test_system_prompt_mentions_every_intent_and_urgency() -> None:
    for intent in prompt.INTENT_IDS:
        assert intent in prompt.SYSTEM_PROMPT
    for urgency in prompt.URGENCY_LABELS:
        assert urgency in prompt.SYSTEM_PROMPT
