"""Gazetteer resolution: exact, multi-token, Urdu script and fuzzy matches (FR-13).

T-08 (entity values) and the WP-E7 acceptance case: ``hbl`` / ``HBL`` / ``habib bank`` /
``حبیب بینک`` all resolve to ``bank:hbl`` with the fixture gazetteer.
"""

from __future__ import annotations

import pytest

from farhang.entities import resolve
from tests.entities.entity_fixtures import (PKT_NOW, entity_pack, hi_pack,  # noqa: F401
                                            norm_tokens, ur_pack)


def _entities(text: str, pack):
    return resolve(norm_tokens(text), pack, PKT_NOW)


def _by_id(entities, entity_id: str):
    return [e for e in entities if e.id == entity_id]


@pytest.mark.parametrize("text", ["hbl", "HBL", "Hbl", "habib bank", "Habib Bank", "حبیب بینک"])
def test_AT_01_1_hbl_aliases_resolve_to_bank_hbl(entity_pack, text):
    hits = _by_id(_entities(text, entity_pack), "bank:hbl")
    assert len(hits) == 1
    entity = hits[0]
    assert entity.type == "bank"
    assert entity.method == "exact"
    assert entity.score == 1.0
    assert entity.surface == text
    assert entity.span == (0, len(text))


def test_AT_01_1_case_insensitive_multiword_matches_whole_phrase(entity_pack):
    entities = _entities("main HABIB BANK gaya", entity_pack)
    assert [e.id for e in entities] == ["bank:hbl"]
    entity = entities[0]
    assert entity.surface == "HABIB BANK"
    assert entity.span == (5, 15)
    assert entity.token_idxs == (1, 2)


def test_urdu_script_alias_matches_by_raw_text(entity_pack):
    entities = _entities("حبیب بینک ne paise kate", entity_pack)
    assert [e.id for e in entities] == ["bank:hbl"]
    assert entities[0].surface == "حبیب بینک"


def test_longest_alias_wins_over_shorter_one(entity_pack):
    """'habib bank' must beat the bare 'hbl' style token (R-16)."""
    entities = _entities("habib bank account", entity_pack)
    assert len(entities) == 1
    assert entities[0].surface == "habib bank"


def test_two_word_alias_is_not_split_into_two_entities(entity_pack):
    entities = _entities("bank alfalah se", entity_pack)
    assert [e.id for e in entities] == ["bank:alfalah"]
    assert entities[0].surface == "bank alfalah"


def test_wallets_are_recognised_as_entities(entity_pack):
    entities = _entities("easypaisa pe bheja", entity_pack)
    assert [(e.id, e.type) for e in entities] == [("wallet:easypaisa", "wallet")]


@pytest.mark.parametrize(
    ("text", "entity_id"),
    [("jazzcash", "wallet:jazzcash"), ("sadapay", "wallet:sadapay"),
     ("jazz", "telco:jazz"), ("zong", "telco:zong"), ("visa", "card_brand:visa")],
)
def test_entity_types_are_classified(entity_pack, text, entity_id):
    entities = _entities(text, entity_pack)
    assert [e.id for e in entities] == [entity_id]


def test_surface_and_span_agree_with_the_message(entity_pack):
    text = "kal easypaisa se 5k bheja"
    for entity in _entities(text, entity_pack):
        assert text[entity.span[0]:entity.span[1]] == entity.surface


def test_entities_are_ordered_by_first_token(entity_pack):
    entities = _entities("easypaisa aur jazzcash aur hbl", entity_pack)
    assert [e.id for e in entities] == ["wallet:easypaisa", "wallet:jazzcash", "bank:hbl"]
    starts = [e.span[0] for e in entities]
    assert starts == sorted(starts)


def test_token_idxs_points_at_the_matched_tokens(entity_pack):
    entities = _entities("please habib bank help", entity_pack)
    assert entities[0].token_idxs == (1, 2)


def test_unmatched_entity_near_miss_below_threshold_gives_nothing(entity_pack):
    """UC-01 9a: a near miss below the threshold must not create an entity."""
    assert _entities("qwertyuiop", entity_pack) == []


def test_no_gazetteer_means_no_gazetteer_entities(entity_pack):
    empty = entity_pack.model_copy(update={"gazetteer": {}})
    assert resolve(norm_tokens("habib bank easypaisa"), empty, PKT_NOW) == []


def test_empty_token_list_returns_nothing(entity_pack):
    assert resolve([], entity_pack, PKT_NOW) == []


@pytest.mark.parametrize("text", ["hbl", "habib bank", "easypaisa"])
def test_real_ur_pack_matches_common_entities(ur_pack, text):
    entities = _entities(text, ur_pack)
    assert entities and entities[0].method == "exact"
    assert entities[0].id is not None


def test_real_hi_pack_matches_hinglish_wallets(hi_pack):
    entities = _entities("paytm se 5k bheja", hi_pack)
    ids = [e.id for e in entities]
    assert "wallet:paytm" in ids


def test_both_packs_keep_their_own_gazetteer(ur_pack, hi_pack):
    assert _entities("hbl", ur_pack) and not _entities("hbl", hi_pack)
    assert _entities("hdfc bank", hi_pack) and not _entities("hdfc bank", ur_pack)


# --------------------------------------------------------------------------- fuzzy matching

def test_fuzzy_matches_a_one_letter_typo(entity_pack):
    entities = resolve(norm_tokens("easypaisaa pe bheja"), entity_pack, PKT_NOW)
    assert [e.id for e in entities] == ["wallet:easypaisa"]
    assert entities[0].method == "fuzzy"
    assert 0.85 <= entities[0].score < 1.0


def test_fuzzy_matches_a_doubled_letter_typo(entity_pack):
    entities = resolve(norm_tokens("meezann bank"), entity_pack, PKT_NOW)
    assert [e.id for e in entities] == ["bank:meezan"]
    assert entities[0].method == "fuzzy"


def test_fuzzy_does_not_fire_at_or_above_one(entity_pack):
    """An exact hit stays 'exact'; fuzzy requires score < 1.0."""
    entities = resolve(norm_tokens("easypaisa"), entity_pack, PKT_NOW)
    assert entities[0].method == "exact"


def test_fuzzy_threshold_comes_from_the_pack():
    """Raising the pack's fuzzy threshold to 1.0 disables fuzzy matches entirely."""
    from farhang.types import NumberRules
    from tests.entities.entity_fixtures import _pack

    strict = _pack("xx-strict", {"easypaisa": ("wallet:easypaisa", "wallet")},
                   NumberRules(), fuzzy=1.0)
    assert resolve(norm_tokens("easypaisaa"), strict, PKT_NOW) == []


def test_fuzzy_defaults_to_085_when_pack_omits_the_key():
    from farhang.types import NumberRules
    from tests.entities.entity_fixtures import _pack

    no_key = _pack("xx-nokey", {"easypaisa": ("wallet:easypaisa", "wallet")},
                   NumberRules(), fuzzy=None)
    assert "fuzzy_entity" not in no_key.thresholds
    entities = resolve(norm_tokens("easypaisaa"), no_key, PKT_NOW)
    assert [e.id for e in entities] == ["wallet:easypaisa"]


def test_fuzzy_skips_short_tokens_to_avoid_bank_code_confusion(entity_pack):
    """hbl/ubl/abl are one edit apart; short tokens are never fuzzy-matched."""
    assert resolve(norm_tokens("hbl"), entity_pack, PKT_NOW)[0].id == "bank:hbl"
    assert resolve(norm_tokens("ubl"), entity_pack, PKT_NOW)[0].id == "bank:ubl"
