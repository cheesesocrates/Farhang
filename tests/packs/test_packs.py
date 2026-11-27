"""WP-E6: pack loading and validation (AT-09.x, AT-18.2, R-30)."""

from __future__ import annotations

import ast
import shutil
import time
from pathlib import Path

import pytest

from farhang.config import load_config
from farhang.errors import PackError
from farhang.packs import _main, load_all, load_pack, phonetic_key_for, validate

ROOT = Path(__file__).resolve().parents[2]
UR = ROOT / "packs" / "ur-roman-en"


@pytest.fixture(scope="module")
def cfg():
    return load_config(ROOT)


def test_real_pack_validates_and_loads_fast(cfg):
    assert validate(UR, cfg) == []
    t0 = time.perf_counter()
    pk = load_pack(UR, cfg)
    assert (time.perf_counter() - t0) < 1.0
    assert pk.id == "ur-roman-en" and pk.graph.canonical_of("nhi") == ("UR:nahi", 1.0, "seed")
    assert ("DEBITED", 1.0, "seed") in pk.graph.concepts_of("kat gaye")
    assert pk.laughter_patterns and pk.gazetteer["hbl"] == ("bank:hbl", "bank")
    assert pk.numbers.multipliers["k"] == 1000
    ph = pk.graph.phrases()
    assert all(len(ph[i][0]) >= len(ph[i + 1][0]) for i in range(len(ph) - 1))  # longest first


def test_load_all_skips_underscore(cfg, tmp_path):
    (tmp_path / "_template").mkdir()
    shutil.copytree(UR, tmp_path / "ur-roman-en")
    assert list(load_all(tmp_path, cfg)) == ["ur-roman-en"]


def _broken(tmp_path, file, old, new):
    d = tmp_path / "ur-roman-en"
    shutil.copytree(UR, d)
    f = d / file
    f.write_text(f.read_text(encoding="utf-8").replace(old, new, 1), encoding="utf-8")
    return d


def test_unknown_concept_reported_with_line(cfg, tmp_path):
    d = _broken(tmp_path, "phrases.tsv", "\tDEBITED", "\tNOT_A_CONCEPT")
    errs = validate(d, cfg)
    assert any(e.startswith("phrases.tsv:") and "NOT_A_CONCEPT" in e for e in errs)
    with pytest.raises(PackError):
        load_pack(d, cfg)


def test_bad_lid_and_missing_file(cfg, tmp_path):
    d = _broken(tmp_path, "seed_lexicon.tsv", "\tUR", "\tXX")
    (d / "gazetteer.tsv").unlink()
    errs = validate(d, cfg)
    assert any("lid: invalid" in e for e in errs) and any(e.startswith("gazetteer.tsv:0: file: missing") for e in errs)


def test_id_must_match_folder(cfg, tmp_path):
    d = tmp_path / "other-name"
    shutil.copytree(UR, d)
    assert any("id: must equal folder" in e for e in validate(d, cfg))


def test_phonetic_key_examples(cfg):
    rules = load_pack(UR, cfg).phonetic
    assert phonetic_key_for("kiya", rules) == "ky"
    assert phonetic_key_for("pesay", rules) == "ps"


def test_cli(capsys):
    out: list[str] = []
    assert _main(["validate", "ur-roman-en", "--root", str(ROOT)], out.append) == 0
    assert "OK" in "".join(out)


def test_no_pack_branches():
    bad = []
    for f in (ROOT / "farhang").rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Compare) and isinstance(node.left, ast.Attribute) and node.left.attr == "id":
                for c in node.comparators:
                    if isinstance(c, ast.Constant) and isinstance(c.value, str) and "-" in c.value:
                        bad.append(f"{f.name}:{node.lineno}")
    assert not bad, bad
