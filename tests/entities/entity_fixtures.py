"""Fixtures for the entities stage (WP-E7).

Two kinds of pack are used:

* ``entity_pack`` — a small, hand-written pack with only the data these tests need. It keeps
  the unit tests independent of the shipped pack content.
* ``ur_pack`` / ``hi_pack`` — the real ``packs/ur-roman-en`` and ``packs/hi-roman-en``
  gazetteers and number rules, read directly so a pack edit is still covered here.

``norm_tokens`` builds the ``NormToken`` list ``resolve()`` consumes. It uses the shared
tokenizer (R-10) but sets the normalised form deterministically, so no other stage has to be
running for these tests.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

import pytest
import yaml

from farhang.graph.store import MemoryGraphStore
from farhang.tokenizer import tokenize_plain
from farhang.types import (EntityType, NormToken, NumberRules, Pack, PhoneticRules)

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
PKT_NOW = datetime(2026, 11, 28, 12, 0)


def _pack(pack_id: str, gazetteer: dict[str, tuple[str, EntityType]],
          numbers: NumberRules, fuzzy: float | None = 0.85) -> Pack:
    thresholds = {"edge_threshold": 0.7, "split_threshold": 0.55, "attach_threshold": 0.75}
    if fuzzy is not None:
        thresholds["fuzzy_entity"] = fuzzy
    return Pack(
        id=pack_id, version="0.1", languages=("ur", "en"), scripts=("latin", "arabic"),
        phonetic=PhoneticRules(substitutions=(("aa", "a"), ("ee", "i"))),
        thresholds=thresholds, weights=(0.3, 0.3, 0.25, 0.15), slang_map={},
        homographs=frozenset(), lid_model_path="", graph=MemoryGraphStore(),
        gazetteer=gazetteer, numbers=numbers, tuned=False, intent_labels=0,
    )


def _real_gazetteer(pack_id: str) -> dict[str, tuple[str, EntityType]]:
    out: dict[str, tuple[str, EntityType]] = {}
    path = ROOT / "packs" / pack_id / "gazetteer.tsv"
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        surface, entity_id, entity_type = (c.strip() for c in line.split("\t")[:3])
        out[" ".join(surface.lower().split())] = (entity_id, entity_type)  # type: ignore[assignment]
    return out


def _real_numbers(pack_id: str) -> NumberRules:
    data = yaml.safe_load((ROOT / "packs" / pack_id / "numbers.yaml").read_text(encoding="utf-8")) or {}
    return NumberRules(
        digits={str(k).lower(): int(v) for k, v in (data.get("digits") or {}).items()},
        multipliers={str(k).lower(): int(v) for k, v in (data.get("multipliers") or {}).items()},
        currency_markers=tuple(str(m).lower() for m in data.get("currency_markers") or ()),
        relative_days={str(k).lower(): int(v) for k, v in (data.get("relative_days") or {}).items()},
    )


@pytest.fixture()
def entity_pack() -> Pack:
    gazetteer: dict[str, tuple[str, EntityType]] = {
        "hbl": ("bank:hbl", "bank"),
        "habib bank": ("bank:hbl", "bank"),
        "حبیب بینک": ("bank:hbl", "bank"),
        "ubl": ("bank:ubl", "bank"),
        "united bank": ("bank:ubl", "bank"),
        "alfalah": ("bank:alfalah", "bank"),
        "bank alfalah": ("bank:alfalah", "bank"),
        "meezan": ("bank:meezan", "bank"),
        "meezan bank": ("bank:meezan", "bank"),
        "easypaisa": ("wallet:easypaisa", "wallet"),
        "easy paisa": ("wallet:easypaisa", "wallet"),
        "jazzcash": ("wallet:jazzcash", "wallet"),
        "sadapay": ("wallet:sadapay", "wallet"),
        "jazz": ("telco:jazz", "telco"),
        "zong": ("telco:zong", "telco"),
        "karachi": ("place:karachi", "place"),
        "کراچی": ("place:karachi", "place"),
        "visa": ("card_brand:visa", "card_brand"),
    }
    numbers = NumberRules(
        digits={"paanch": 5, "panch": 5, "do": 2, "aik": 1, "das": 10, "bees": 20},
        multipliers={"k": 1000, "hazar": 1000, "hazaar": 1000, "sau": 100,
                     "lakh": 100000, "lac": 100000, "crore": 10000000},
        currency_markers=("rs", "rs.", "pkr", "rupee", "rupees", "rupay", "rupaye"),
        relative_days={"aaj": 0, "kal": -1, "parson": -2, "pichlay hafte": -7,
                       "pichle hafte": -7},
    )
    return _pack("xx-entity", gazetteer, numbers)


@pytest.fixture()
def ur_pack() -> Pack:
    return _pack("ur-roman-en", _real_gazetteer("ur-roman-en"), _real_numbers("ur-roman-en"))


@pytest.fixture()
def hi_pack() -> Pack:
    return _pack("hi-roman-en", _real_gazetteer("hi-roman-en"), _real_numbers("hi-roman-en"))


def norm_tokens(text: str, tokens: Sequence[str] | None = None) -> list[NormToken]:
    """Deterministic NormTokens for ``text`` (or an explicit token list)."""
    raw = list(tokens) if tokens is not None else tokenize_plain(text)
    out: list[NormToken] = []
    for i, surface in enumerate(raw):
        lowered = surface.lower()
        lid = "OTH" if (not surface.isalpha() or surface.startswith(("<", "‹"))) else "EN"
        out.append(NormToken(idx=i, text=surface, lid=lid, norm=lowered, method="passthrough"))
    return out
