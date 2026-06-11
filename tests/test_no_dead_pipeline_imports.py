"""Phase 4 invariant: the dead semantic_router / pipelines layer stays deleted.

These modules were removed because they were dead in production. This test
fails if any production code (or conftest) re-introduces an import of them, so
the deletion cannot silently regress.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ["core", "routes", "adapters"]
BANNED_MODULE_PREFIXES = ("core.semantic_router", "semantic_router", "pipelines")


def _python_files():
    for d in SCAN_DIRS:
        yield from (REPO_ROOT / d).rglob("*.py")
    yield REPO_ROOT / "index_and_run.py"
    yield REPO_ROOT / "tests" / "conftest.py"


def _imports_banned(tree: ast.AST) -> list[str]:
    hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith(BANNED_MODULE_PREFIXES):
                    hits.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod.startswith(BANNED_MODULE_PREFIXES):
                hits.append(mod)
    return hits


def test_no_production_import_of_deleted_router_or_pipelines():
    offenders = {}
    for path in _python_files():
        if not path.exists():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        hits = _imports_banned(tree)
        if hits:
            offenders[str(path.relative_to(REPO_ROOT))] = hits
    assert not offenders, f"dead semantic_router/pipelines imports reappeared: {offenders}"


def test_deleted_modules_do_not_import():
    for mod in ("core.semantic_router", "pipelines"):
        with pytest.raises(ModuleNotFoundError):
            __import__(mod)
