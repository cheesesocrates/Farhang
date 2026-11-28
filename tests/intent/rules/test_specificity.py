"""ADR-0009 specificity amendment: a two-concept signature outranks a one-concept one."""
from __future__ import annotations

from pathlib import Path

from farhang import config
from farhang.intent.rules import rule_scores, signature_matches
from farhang.types import ConceptHit

ROOT = Path(__file__).resolve().parents[3]


def _hits(*concepts: str) -> list[ConceptHit]:
    return [ConceptHit(concept=c, phrase=c.lower(), token_idxs=(i,), weight=1.0, source="seed") for i, c in enumerate(concepts)]


def test_two_concept_signature_beats_one_concept_signature() -> None:
    cfg = config.load_config(ROOT)
    s = rule_scores(_hits("BALANCE", "DEBITED", "NOT_RECEIVED"), cfg)
    assert s["transfer_failed"] == 1.0
    assert 0.8 <= s["balance_inquiry"] < s["transfer_failed"]


def test_single_set_scores_and_no_match_is_zero() -> None:
    cfg = config.load_config(ROOT)
    s = rule_scores(_hits("REFUND"), cfg)
    assert 0.8 <= s["refund_request"] <= 0.9
    assert s["card_block"] == 0.0
    assert all(0.0 <= v <= 1.0 for v in s.values())
    assert {m[1] for m in signature_matches(_hits("REFUND"), cfg)} == {"refund_request"}
