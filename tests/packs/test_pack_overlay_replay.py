"""Human feedback edges survive a restart: load_pack replays the overlay (ADR-0017, UC-06)."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from farhang import config, packs
from farhang.graph.store import overlay_path
from farhang.types import OverlayEdge

ROOT = Path(__file__).resolve().parents[2]


def _cfg(tmp_path: Path):  # type: ignore[no-untyped-def]
    cfg = config.load_config(ROOT)
    return cfg.model_copy(update={"paths": cfg.paths.model_copy(update={"state": tmp_path / "state"})})


def test_overlay_edges_are_replayed_on_load(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    before = packs.load_pack(ROOT / "packs" / "ur-roman-en", cfg)
    assert before.graph.lid_override("zzqword") is None
    path = overlay_path(cfg, "ur-roman-en")
    path.parent.mkdir(parents=True, exist_ok=True)
    edge = OverlayEdge(ts=datetime(2026, 11, 28, tzinfo=timezone.utc), pack="ur-roman-en",
                       edge="LID_OVERRIDE", frm="zzqword", to="OTH", reviewer="r1")
    other = edge.model_copy(update={"pack": "hi-roman-en", "frm": "otherpack"})
    path.write_text(edge.model_dump_json() + "\n" + other.model_dump_json() + "\nnot json\n", encoding="utf-8")
    after = packs.load_pack(ROOT / "packs" / "ur-roman-en", cfg)
    assert after.graph.lid_override("zzqword") == "OTH"
    assert after.graph.lid_override("otherpack") is None  # other packs' edges are ignored


def test_no_overlay_file_is_fine(tmp_path: Path) -> None:
    pk = packs.load_pack(ROOT / "packs" / "ur-roman-en", _cfg(tmp_path))
    assert pk.graph.lid_override("hbl") == "OTH"
