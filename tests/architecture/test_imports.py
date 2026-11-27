"""Dependency rules (farhang/CONTRACT.md, ADR-0001)."""

from __future__ import annotations

import ast
from pathlib import Path

PKG = Path(__file__).resolve().parents[2] / "farhang"
STAGES = {"tokenizer", "privacy", "lid", "normalise", "entities", "concepts", "intent", "router"}
FORBIDDEN_TOP = {"api", "web", "benchmark", "scripts", "data"}
NETWORK = {"requests", "httpx", "urllib3", "aiohttp", "socket", "http", "openai"}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
            if node.module == "farhang":
                out.update(f"farhang.{a.name}" for a in node.names)
    return out


def _stage_of(path: Path) -> str | None:
    rel = path.relative_to(PKG).parts
    name = rel[0].removesuffix(".py")
    return name if name in STAGES else None


def test_stages_do_not_import_each_other():
    bad = []
    for f in PKG.rglob("*.py"):
        me = _stage_of(f)
        if me is None:
            continue
        for imp in _imports(f):
            parts = imp.split(".")
            if parts[0] == "farhang" and len(parts) > 1 and parts[1] in STAGES and parts[1] != me:
                bad.append(f"{f.name} -> {imp}")
    assert not bad, bad


def test_no_forbidden_or_network_imports():
    bad = []
    for f in PKG.rglob("*.py"):
        for imp in _imports(f):
            top = imp.split(".")[0]
            if top in FORBIDDEN_TOP or top in NETWORK or imp.startswith("urllib.request"):
                bad.append(f"{f.relative_to(PKG)} -> {imp}")
    assert not bad, bad


def test_no_print_calls():
    bad = []
    for f in PKG.rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "print":
                bad.append(str(f.relative_to(PKG)))
    assert not bad, bad
