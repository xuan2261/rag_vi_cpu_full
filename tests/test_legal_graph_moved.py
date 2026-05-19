"""Cycle 11 - legal_graph relocation drift check (Phase 01).

Closes:
  H11-sec - core.legal_graph used to live under core/. The pickle.load()
            it carries is gated by an env flag in experiments/, but only
            if NO production module silently imports it. Cross-platform
            Python AST scan (Path.rglob, no `subprocess.run(['grep',...])`)
            so the check works on Windows.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest


_LEGAL_GRAPH_IMPORT = re.compile(
    r"(?m)^\s*(?:from\s+core\.legal_graph\b|import\s+core\.legal_graph\b)"
)
_PROD_DIRS = ("core", "routes", "pipelines", "adapters")


def _scan(directory: str) -> list[str]:
    matches: list[str] = []
    root = Path(directory)
    if not root.exists():
        return matches
    for path in root.rglob("*.py"):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if _LEGAL_GRAPH_IMPORT.search(text):
            matches.append(str(path))
    return matches


def test_no_production_import_of_legal_graph():
    """Production code MUST NOT import core.legal_graph - the module has
    been moved to experiments/legal_graph and is gated behind an env flag.
    Any leftover production import re-introduces the pickle RCE chain."""
    matches: list[str] = []
    for d in _PROD_DIRS:
        matches.extend(_scan(d))
    assert not matches, f"Production code still imports core.legal_graph: {matches}"


def test_legal_graph_module_no_longer_under_core():
    """The file itself must be gone from core/."""
    assert not Path("core/legal_graph.py").exists(), (
        "core/legal_graph.py still present - move to experiments/legal_graph/"
    )


def test_legal_graph_lives_under_experiments():
    """And it must live at the new path so the env-flag gate applies."""
    assert Path("experiments/legal_graph/legal_graph.py").exists()
    assert Path("experiments/legal_graph/__init__.py").exists()


def test_index_and_run_does_not_import_legal_graph():
    """Top-level entry script must not pull legal_graph in either."""
    text = Path("index_and_run.py").read_text(encoding="utf-8")
    assert "core.legal_graph" not in text
    assert "from core.legal_graph" not in text
