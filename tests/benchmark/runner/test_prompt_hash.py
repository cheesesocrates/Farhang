"""AT-13.4: two models receive identical prompts, so the hash matches per item (R-40)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchmark import prompt, run_llm


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_AT_13_4_identical_prompt_hash_across_models(
    mock_server: Any, items: list[dict[str, Any]], tmp_path: Path
) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("model-a", items, client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    run_llm.run("model-b", items, client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)

    by_model = {
        "a": {r["item_id"]: r["prompt_sha256"] for r in _read(tmp_path / "predictions" / "llm-model-a.jsonl")},
        "b": {r["item_id"]: r["prompt_sha256"] for r in _read(tmp_path / "predictions" / "llm-model-b.jsonl")},
    }
    assert by_model["a"] == by_model["b"]

    # And the recorded hash equals the hash of the prompt actually sent.
    for item in items:
        assert by_model["a"][item["item_id"]] == prompt.prompt_sha256(item)


def test_prompt_hash_is_deterministic_and_item_specific(items: list[dict[str, Any]]) -> None:
    first = prompt.prompt_sha256(items[0])
    assert first == prompt.prompt_sha256(items[0])
    assert first != prompt.prompt_sha256(items[1])


def test_only_the_model_field_differs_between_requests(
    mock_server: Any, items: list[dict[str, Any]], tmp_path: Path
) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("model-a", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    run_llm.run("model-b", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)

    first, second = mock_server.state.requests
    assert first.pop("model") == "model-a"
    assert second.pop("model") == "model-b"
    assert first == second
