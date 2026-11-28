from: WP-V1
target: data/loaders.py
owner: WP-D7
blocking: no
reason: |
  UC-11 step 1-2 requires token-level LID gold aligned to the shared tokenizer's
  tokens, and UC-16 stores it at `data/human/<lang>/lid_gold.jsonl` with the
  schema `{msg_id, tokens:[...], lid:[...], annotator_id}`. `data/loaders.py`
  exposes `load_split()` and `load_synthetic()` but nothing for token LID gold,
  so `benchmark/build_benchmark.py` resolves that one path itself against
  `loaders._ROOT`. That keeps a single source of truth for the data root, but it
  reaches into a private name and bypasses the guard that `loaders.py` owns.

  Not blocking: the builder works today and its tests cover present/absent/
  misaligned gold. A public reader would let the builder drop the private-name
  access and get the same LeakageError protection as the splits.
proposal: |
  Add to `data/loaders.py`:

      def load_lid_gold(lang: str) -> dict[str, list[dict]]:
          """Load token LID gold for a language, grouped by msg_id, annotations in order."""
          if lang not in {"ur", "hi"}:
              raise LeakageError("Invalid language for lid gold")
          path = _safe(_ROOT / "human" / lang / "lid_gold.jsonl")
          if not path.is_file():
              return {}
          grouped: dict[str, list[dict]] = {}
          for row in _read(path):
              grouped.setdefault(row["msg_id"], []).append(row)
          for rows in grouped.values():
              rows.sort(key=lambda row: str(row.get("annotator_id", "")))
          return grouped

  WP-V1 will then replace its `_load_lid_gold()` body with one call to
  `loaders.load_lid_gold(lang)`.
test: tests/benchmark/build/test_build_lid.py::test_lid_sidecar_is_aligned_and_used

resolution:
  decision: <pending>
  by: <WP-D7>
  at: <ISO-8601>
  commit: <sha>
  note: |
    If WP-D7 prefers a different name or signature, any reader that returns
    {msg_id: [annotation rows sorted by annotator_id]} works; WP-V1 has no
    preference beyond the LeakageError guard staying in `loaders.py`.
