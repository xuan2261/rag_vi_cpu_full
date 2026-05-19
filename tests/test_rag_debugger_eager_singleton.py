"""Phase 04 — rag_debugger eager singleton (H3-refac).

The module-level `rag_debugger` instance must be created at import time, NOT
lazily. The split into core/debug/* must preserve this contract so callers
that do `from core.rag_debugger import rag_debugger` always get the same
RAGDebugger object during the lifetime of the process.
"""

from __future__ import annotations

import importlib
import sys


def test_rag_debugger_module_attr_is_eager():
    """Importing the module evaluates the singleton — `rag_debugger` is bound
    immediately, not behind a lazy property."""
    if "core.rag_debugger" in sys.modules:
        del sys.modules["core.rag_debugger"]
    mod = importlib.import_module("core.rag_debugger")

    assert hasattr(mod, "rag_debugger"), "module-level `rag_debugger` missing"
    assert mod.rag_debugger is not None, "rag_debugger should be eagerly instantiated"


def test_repeated_import_returns_same_object():
    """Within a single process import path, multiple `from core.rag_debugger
    import rag_debugger` resolve to the same object (singleton contract)."""
    from core.rag_debugger import rag_debugger as ref1
    from core.rag_debugger import rag_debugger as ref2

    assert ref1 is ref2


def test_singleton_is_ragdebugger_instance():
    from core.rag_debugger import RAGDebugger, rag_debugger

    assert isinstance(rag_debugger, RAGDebugger)


def test_module_does_not_reset_on_second_import():
    """importlib.import_module should NOT re-instantiate the module-level
    singleton when the module is already loaded — Python's import cache
    protects this."""
    from core.rag_debugger import rag_debugger as before

    importlib.import_module("core.rag_debugger")
    from core.rag_debugger import rag_debugger as after

    assert before is after
