"""Config loading (WP-00, ADR-0020)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from farhang.config import load_config
from farhang.errors import ConfigError

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "common" / "config"


def test_fixture_config_loads(app_config):
    assert "out_of_scope" in app_config.intents
    assert app_config.combine_alpha == 0.6
    assert frozenset({"OTP", "ASKED_BY_CALLER"}) in app_config.fraud_pairs
    assert app_config.intents["fraud_report"].action_template == ""


def test_real_config_loads_if_present():
    if not (ROOT / "config" / "concepts.yaml").exists():
        pytest.skip("real config not merged yet")
    cfg = load_config(ROOT)
    assert len(cfg.intents) == 15


def test_unknown_concept_names_file_and_field(tmp_path):
    d = tmp_path / "config"
    shutil.copytree(FIX, d)
    f = d / "intents" / "banking.yaml"
    f.write_text(f.read_text(encoding="utf-8").replace("[[CARD, LOST]]", "[[CARD, NOPE]]"), encoding="utf-8")
    with pytest.raises(ConfigError) as e:
        load_config(tmp_path)
    assert "banking.yaml" in str(e.value) and "NOPE" in str(e.value)


def test_missing_router_field(tmp_path):
    d = tmp_path / "config"
    shutil.copytree(FIX, d)
    (d / "router.yaml").write_text("version: '1.0'\ntau: 0.8\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="router.yaml"):
        load_config(tmp_path)
