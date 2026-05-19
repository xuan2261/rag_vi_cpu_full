"""Cycle 11 — Pickle disable + experimental gate (Phase 01).

Closes:
  H11-sec — legal_graph.LegalGraphRAG.load_from_disk() calls pickle.load()
            on a path passed by the caller. With KB upload writes possible
            (covered by Cycle 7) an attacker who can write a `.pkl` file
            under DATA_DIR + flip the experimental flag gets RCE on import
            of the picked graph. Two-step containment: (1) module is
            disabled by default — must opt in via env flag; (2) doc the
            threat model so future work can switch to JSON.
"""
from __future__ import annotations

import sys

import pytest


def _purge_experiments():
    for mod in list(sys.modules):
        if mod == "experiments" or mod.startswith("experiments."):
            del sys.modules[mod]


class TestLegalGraphPickleDisabled:
    def test_import_without_env_flag_raises(self, monkeypatch):
        monkeypatch.delenv("ENABLE_EXPERIMENTAL_LEGAL_GRAPH", raising=False)
        _purge_experiments()
        with pytest.raises(ImportError, match="experimental"):
            from experiments.legal_graph import legal_graph  # noqa: F401

    def test_import_with_flag_succeeds(self, monkeypatch):
        monkeypatch.setenv("ENABLE_EXPERIMENTAL_LEGAL_GRAPH", "1")
        _purge_experiments()
        from experiments.legal_graph import legal_graph

        assert legal_graph is not None

    def test_pickle_load_warning_documented(self, monkeypatch):
        """Either pickle.load is gone (replaced with json), or wrapped with
        an explicit '# SAFETY:' comment explaining the threat model."""
        from pathlib import Path

        source = Path("experiments/legal_graph/legal_graph.py").read_text(
            encoding="utf-8"
        )
        assert "pickle.load" not in source or "# SAFETY:" in source

    def test_init_module_doc_warns_about_pickle(self):
        """Anyone reading __init__.py must see the pickle warning."""
        from pathlib import Path

        init_text = Path("experiments/legal_graph/__init__.py").read_text(
            encoding="utf-8"
        )
        assert "pickle" in init_text.lower()
        assert "ENABLE_EXPERIMENTAL_LEGAL_GRAPH" in init_text
