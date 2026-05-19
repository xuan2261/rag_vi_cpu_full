"""Debug pipeline facade (Phase 04 split).

Implementation lives in core/debug/* — this module re-exports the
public surface so existing callers keep working unchanged. The
module-level `rag_debugger` singleton is INSTANTIATED EAGERLY here
(matches Phase 03 H3-refac contract verified by
tests/test_rag_debugger_eager_singleton.py).

Submodules:
  - core.debug.dataclasses_models — DebugBreakpoint, DebugTrace, DebugSession
  - core.debug.safe_eval          — _validate_session_id, _persist_enabled,
                                    _debug_dir, _strip_value_for_redact,
                                    _safe_eval_condition
  - core.debug.session_manager    — RAGDebugger
"""

from __future__ import annotations

from core.debug.dataclasses_models import DebugBreakpoint, DebugSession, DebugTrace
from core.debug.safe_eval import (
    _debug_dir,
    _persist_enabled,
    _safe_eval_condition,
    _strip_value_for_redact,
    _validate_session_id,
)
from core.debug.session_manager import RAGDebugger

# Eager module-level singleton (H3-refac contract).
rag_debugger = RAGDebugger()


__all__ = [
    "rag_debugger",
    "RAGDebugger",
    "DebugBreakpoint",
    "DebugSession",
    "DebugTrace",
]
