"""Shared fixtures (WP-00)."""

from __future__ import annotations

from pathlib import Path

import pytest

from farhang.config import load_config
from farhang.graph.store import MemoryGraphStore
from farhang.pipeline import Pipeline
from farhang.types import AppConfig, ModelBundle, NumberRules, Pack, PhoneticRules

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
CANARIES = ("35202-1234567-1", "03001234567", "PK36SCBL0000001123456702",
            "4111 1111 1111 1111", "ali@example.com")


@pytest.fixture(scope="session")
def app_config() -> AppConfig:
    return load_config(ROOT, config_dir=FIXTURES / "common" / "config")


def make_mini_pack() -> Pack:
    g = MemoryGraphStore(
        variants={"nhi": ("UR:nahi", 1.0, "seed"), "nahi": ("UR:nahi", 1.0, "seed"),
                  "pese": ("UR:paise", 1.0, "seed"), "paise": ("UR:paise", 1.0, "seed")},
        expresses={"kat gaye": [("DEBITED", 0.9, "seed")], "mila nahi": [("NOT_RECEIVED", 0.95, "seed")],
                   "paise": [("MONEY", 0.8, "seed")]},
        keys={"ps": ["UR:paise"], "nh": ["UR:nahi"]},
    )
    return Pack(id="xx-mini", version="0.1", languages=("xx", "en"), scripts=("latin",),
                phonetic=PhoneticRules(substitutions=(("aa", "a"), ("ee", "i"))),
                thresholds={"edge_threshold": 0.6, "split_threshold": 0.4, "attach_threshold": 0.7,
                            "fuzzy_entity": 0.85},
                weights=(0.4, 0.3, 0.2, 0.1), slang_map={"plz": "please", "acc": "account"},
                homographs=frozenset({"main", "se"}), lid_model_path="", graph=g,
                gazetteer={"easypaisa": ("wallet:easypaisa", "wallet")},
                numbers=NumberRules(digits={"paanch": 5}, multipliers={"k": 1000, "hazar": 1000}),
                tuned=False, intent_labels=0, laughter_patterns=("(ha){2,}h?",))


@pytest.fixture()
def mini_pack() -> Pack:
    return make_mini_pack()


@pytest.fixture()
def pipeline(app_config: AppConfig) -> Pipeline:
    return Pipeline(app_config, {"xx-mini": make_mini_pack()}, ModelBundle())
