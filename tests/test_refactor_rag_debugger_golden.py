"""Phase 04 Sprint 1 — rag_debugger golden behaviour capture.

Pin the breakpoint+session lifecycle so the upcoming split into
core/debug/* doesn't change observable behaviour.
"""

from __future__ import annotations

import re

import pytest


class TestSessionLifecycle:
    def test_session_id_format(self):
        from core.rag_debugger import RAGDebugger

        dbg = RAGDebugger()
        dbg.config["enabled"] = True
        sid = dbg.start_session()
        # Phase 03 Cycle 8 added the uuid suffix
        assert re.match(r"^debug_\d+_[0-9a-f]{8}$", sid), (
            f"unexpected session_id format: {sid!r}"
        )

    def test_disabled_returns_empty_session_id(self):
        from core.rag_debugger import RAGDebugger

        dbg = RAGDebugger()
        dbg.config["enabled"] = False
        assert dbg.start_session() == ""

    def test_active_session_tracked(self):
        from core.rag_debugger import RAGDebugger

        dbg = RAGDebugger()
        dbg.config["enabled"] = True
        sid = dbg.start_session()
        assert sid in dbg.active_sessions

    def test_end_session_removes_entry(self):
        from core.rag_debugger import RAGDebugger

        dbg = RAGDebugger()
        dbg.config["enabled"] = True
        sid = dbg.start_session()
        dbg.end_session(sid)
        assert sid not in dbg.active_sessions


class TestBreakpointBasics:
    def test_breakpoint_records_when_enabled(self):
        from core.rag_debugger import RAGDebugger

        dbg = RAGDebugger()
        dbg.config["enabled"] = True
        sid = dbg.start_session()
        # Use a default-registered breakpoint name (only registered names fire)
        dbg.breakpoint("request_start", session_id=sid, question="hello", kb="default")
        traces = dbg.active_sessions[sid].traces
        assert len(traces) >= 1
        assert traces[-1].step_name == "request_start"

    def test_breakpoint_no_op_when_disabled(self):
        from core.rag_debugger import RAGDebugger

        dbg = RAGDebugger()
        dbg.config["enabled"] = False
        # Should not raise even without active session
        dbg.breakpoint("request_start", session_id="missing", question="x")


class TestModuleSingleton:
    def test_module_level_rag_debugger_instance(self):
        """Module-level `rag_debugger` is the canonical singleton used by
        the rest of the codebase. Must be a RAGDebugger instance."""
        from core.rag_debugger import RAGDebugger, rag_debugger

        assert isinstance(rag_debugger, RAGDebugger)

    def test_singleton_is_eager(self):
        """Plan H3-refac: rag_debugger must be instantiated at import time
        (eager), not lazily, so multiple imports see the same object."""
        from core import rag_debugger as mod1
        import importlib
        mod2 = importlib.reload(mod1)
        # After reload it's a NEW instance — but within a single import
        # it must be the SAME object
        from core.rag_debugger import rag_debugger as second_ref
        assert mod2.rag_debugger is second_ref
