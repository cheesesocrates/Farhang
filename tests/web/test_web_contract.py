"""Static checks for the no-build frontend and its API fixture contract."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"


def test_AT_05_1_live_reads_golden_response_fields():
    fixture = json.loads((ROOT / "tests/fixtures/common/understand_golden.json").read_text(encoding="utf-8"))
    script = (WEB / "app.js").read_text(encoding="utf-8")
    for field in ("masked_text", "masked_spans", "tokens", "entities", "concepts", "intent", "urgency", "route", "explanation", "timing_ms", "normalised_text", "pack_version"):
        assert field in fixture
        assert f".{field}" in script
    for field in ("t", "lid", "norm", "method"):
        assert field in fixture["tokens"][0]
        assert f"token.{field}" in script
    assert all(len(edge) == 4 for edge in fixture["explanation"])


def test_AT_05_2_explanation_requested():
    script = (WEB / "app.js").read_text(encoding="utf-8")
    assert "explain: true" in script
    assert "edge[0]" in script and "edge[1]" in script and "edge[3]" in script


def test_AT_05_3_keyboard_controls_and_manual_checklist():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    script = (WEB / "app.js").read_text(encoding="utf-8")
    assert '<form id="understand-form">' in html
    assert "item.tabIndex = 0" in script
    assert (WEB.parent / "tests/web/MANUAL.md").exists()


def test_AT_14_1_results_are_loaded_not_hardcoded():
    script = (WEB / "app.js").read_text(encoding="utf-8")
    assert "api('/v1/benchmark')" in script
    assert "tableFromRows(rows)" in script
    assert not re.search(r"<td[^>]*>\s*\d", script, re.I)


def test_AT_14_2_missing_results_empty_state():
    assert "No results yet: run the referee." in (WEB / "app.js").read_text(encoding="utf-8")


def test_static_assets_have_no_external_origins():
    assert (WEB / "index.html").exists()
    assert (WEB / "app.js").exists()
    for path in WEB.rglob("*"):
        if path.suffix in {".html", ".js", ".css", ".json"}:
            assert not re.search(r"https?://(?!www\.w3\.org/2000/svg)", path.read_text(encoding="utf-8")), path


def test_no_message_persistence_or_browser_dialogs():
    script = (WEB / "app.js").read_text(encoding="utf-8")
    assert "localStorage" not in script
    assert not re.search(r"\b(?:alert|confirm|prompt)\s*\(", script)
