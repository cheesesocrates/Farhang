import json
from types import SimpleNamespace

from farhang.insights import JsonlSink, NullSink, load_records


def test_AT_15_2_sink_never_stores_message_or_token_text(tmp_path, app_config):
    paths = app_config.paths.model_copy(update={"state": tmp_path})
    cfg = app_config.model_copy(update={"paths": paths})
    secret = "35202-1234567-1"
    result = SimpleNamespace(message_id="id", pack_version="mini@1", masked_text=secret,
                             normalised_text=secret,
                             intent=SimpleNamespace(top=SimpleNamespace(intent="a", confidence=0.8), urgency="NORMAL"),
                             route=SimpleNamespace(route="HANDLE"),
                             concepts=[SimpleNamespace(concept="X"), SimpleNamespace(concept="X")],
                             tokens=[SimpleNamespace(method="unknown_variant", text=secret)])
    sink = JsonlSink(cfg, source="replay")
    sink.write(result, "north")
    NullSink().write(result, None)
    raw = sink.path.read_text(encoding="utf-8")
    assert secret not in raw
    data = json.loads(raw)
    assert all("text" not in key for key in data)
    assert data["unknown_surfaces"] == 1
    assert data["concepts"] == ["X"]
    assert data["source"] == "replay"
    assert load_records(sink.path)[0].pack == "mini"
    assert load_records(tmp_path / "missing") == []
