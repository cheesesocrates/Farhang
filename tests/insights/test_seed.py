import json

import pytest

from scripts.seed_insights import _read_input, _safe_path


def test_replay_input_rejects_test_writers_and_unlabelled_rows(tmp_path):
    path = tmp_path / "rows.jsonl"
    def write(row):
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    write({"text": "example", "source": "human", "split": "train", "writer_id": "w"})
    assert len(_read_input(path, {"w": "train"})) == 1
    with pytest.raises(ValueError):
        _read_input(path, {"w": "test"})
    write({"text": "example", "source": "synthetic", "split": "test"})
    with pytest.raises(ValueError):
        _read_input(path, {})
    write({"text": "example", "source": "synthetic"})
    with pytest.raises(ValueError):
        _read_input(path, {})


def test_replay_forbids_benchmark_and_human_test_paths(tmp_path):
    for name in ("benchmark/v1/items.jsonl", "data/human/ur/test-items.jsonl"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        with pytest.raises(ValueError):
            _safe_path(path)
