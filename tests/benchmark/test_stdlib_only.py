import ast
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
REFEREE_PATH = REPO_ROOT / "benchmark" / "referee.py"

FORBIDDEN = {"numpy", "pandas", "scipy", "sklearn", "requests", "pydantic", "farhang"}


def _imported_modules(tree):
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                modules.add(node.module)
    return modules


def test_referee_exists():
    assert REFEREE_PATH.is_file()


def test_referee_imports_only_stdlib():
    tree = ast.parse(REFEREE_PATH.read_text(encoding="utf-8"))
    modules = _imported_modules(tree)
    assert modules, "referee.py should import modules"

    for module in modules:
        top_level = module.split(".")[0]
        assert top_level in sys.stdlib_module_names, f"non-stdlib import: {module}"
        assert top_level not in FORBIDDEN, f"forbidden import: {module}"


def test_referee_does_not_import_farhang():
    source = REFEREE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assert not any("farhang" in module for module in _imported_modules(tree))
