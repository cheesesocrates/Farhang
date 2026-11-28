from: WP-V1
target: pyproject.toml
owner: WP-00
blocking: no
reason: |
  WP-V1's write set is exactly `tests/benchmark/build/` (work-packages.md), but
  pytest's default `norecursedirs` includes the glob `build`. As a result the 64
  tests in `tests/benchmark/build/` are collected when that path is passed
  explicitly (`pytest tests/benchmark/build -q` -> 64 passed) but silently
  skipped by the full run (`pytest -q` -> 432 tests both before and after the
  folder was added). A passing WP therefore does not actually run its own tests
  in CI or in the Definition of Done command, which defeats AT-11.1..11.3 in the
  aggregate suite.

  This is not blocking the implementation: the area command passes. It needs the
  integrator to make the full suite collect `tests/benchmark/build/`. Because
  `pyproject.toml` is Integrator-owned (AGENTS §3), WP-V1 does not edit it.
proposal: |
  In `pyproject.toml` `[tool.pytest.ini_options]`, add an explicit
  `norecursedirs` that keeps the usual defaults but no longer excludes a
  directory literally named `build` anywhere in the tree:

      [tool.pytest.ini_options]
      pythonpath = ["."]
      testpaths = ["tests"]
      norecursedirs = ["*.egg", ".*", "_darcs", "node_modules", "venv", "{arch}", "dist"]

  Then `pytest -q` collects `tests/benchmark/build/` and the suite count rises by
  64. Verify with:
      pytest --collect-only -q | grep test_build_guards
test: tests/benchmark/build/test_build_guards.py::test_AT_11_1_every_gold_row_is_marked_human

resolution:
  decision: <pending>
  by: <WP-00>
  at: <ISO-8601>
  commit: <sha>
  note: |
    Suggested alternative if WP-00 prefers not to change norecursedirs globally:
    rename the WP path in work-packages.md to `tests/benchmark/test_build/`. Either
    fix unblocks the full suite; WP-V1 has no preference.
