"""The measurement code imports from the standard library only (R-53, NFR-08).

This is the runner-side sister of WP-V2's ``tests/benchmark/test_stdlib_only.py`` (which
covers ``referee.py``). It scans my three modules by AST so a future import cannot sneak in.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULES = ("prompt.py", "probe.py", "run_llm.py")
BENCHMARK_DIR = ROOT / "benchmark"


def _top_level_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # relative import inside benchmark belongs to us
                continue
            if node.module:
                found.add(node.module.split(".")[0])
    return found


def test_modules_exist() -> None:
    for name in MODULES:
        assert (BENCHMARK_DIR / name).exists(), name


def test_only_stdlib_and_local_imports() -> None:
    allowed_local = {"benchmark", "prompt", "probe", "run_llm"}
    stdlib = set(sys.stdlib_module_names)
    bad: list[str] = []
    for name in MODULES:
        for top in _top_level_imports(BENCHMARK_DIR / name):
            if top in allowed_local or top in stdlib or top == "__future__":
                continue
            bad.append(f"{name} -> {top}")
    assert not bad, bad


def test_no_forbidden_libraries() -> None:
    forbidden = {"numpy", "pandas", "sklearn", "scipy", "requests", "httpx", "openai", "aiohttp"}
    for name in MODULES:
        assert not (_top_level_imports(BENCHMARK_DIR / name) & forbidden), name
