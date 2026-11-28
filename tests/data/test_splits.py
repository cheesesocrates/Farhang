import hashlib
import json

from data import splits


def _row(msg_id, writer, text, template=None, lang="ur"):
    row = {"msg_id": msg_id, "writer_id": writer, "text": text, "intent": "test_intent",
           "source": "human", "lang": lang}
    if template is not None:
        row["template_id"] = template
    return row


def _input(root, rows, lang="ur"):
    path = root / "human" / lang / "messages.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_AT_16_2_writer_template_and_exact_deduplication(tmp_path):
    rows = [_row("1", "a", "Hello, WORLD!", "t"), _row("2", "b", "other text", "t"),
            _row("3", "c", "hello world"), _row("4", "d", "unique fourth"),
            _row("5", "e", "unique fifth")]
    _input(tmp_path, rows)
    manifest = splits._create("ur", 13, False, tmp_path)
    writers = manifest["writers"]
    assert all(not set(writers[a]) & set(writers[b]) for a, b in
               (("train", "dev"), ("train", "test"), ("dev", "test")))
    assert any({"a", "b"} <= set(group) for group in writers.values())
    output = []
    for split in ("train", "dev", "test"):
        content = (tmp_path / "splits" / "ur" / (split + ".jsonl")).read_bytes()
        assert manifest["sha256"][split] == hashlib.sha256(content).hexdigest()
        output.extend(json.loads(line) for line in content.splitlines())
    assert len(output) == 4
    assert len({splits._normalise(row["text"]) for row in output}) == 4
    assert splits._create("ur", 13, False, tmp_path) == manifest


def test_near_duplicates_flagged_across_splits(tmp_path):
    rows = [_row(str(i), str(i), text) for i, text in enumerate(
        ["abcdefghijklmnopqrstuvwxyz", "abcdefghijklmnopqrstuvwxyzz", "different words", "another message"])]
    _input(tmp_path, rows)
    # The test chooses a seed whose grouping separates the pair, without relying on hash order.
    for seed in range(30):
        manifest = splits._create("ur", seed, False, tmp_path)
        if manifest["near_duplicates"]:
            assert manifest["near_duplicates"][0]["char_3gram_jaccard"] >= 0.8
            break
    else:
        raise AssertionError("No cross-split near-duplicate flag")


def test_all_test_hinglish(tmp_path):
    _input(tmp_path, [_row("1", "a", "message one", lang="hi"),
                      _row("2", "b", "message two", lang="hi")], "hi")
    manifest = splits._create("hi", 13, True, tmp_path)
    assert manifest["writers"]["train"] == manifest["writers"]["dev"] == []
    assert manifest["writers"]["test"] == ["a", "b"]
