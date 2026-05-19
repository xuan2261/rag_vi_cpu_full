"""Phase 03 Cycle 8 — RAG debugger session UUID tiebreaker.

The pre-fix code used `f"debug_{int(time.time() * 1000)}"` as session_id.
On Windows time.time() resolution is ~15.6ms — 100 concurrent start_session
calls in the same millisecond produce identical IDs, which silently collide
in `self.active_sessions[session_id] = session` (last writer wins → dropped
sessions, dangling thread-locals).

Contract: appending a uuid4 hex slug guarantees uniqueness even at coarse
clock resolution.
"""

from __future__ import annotations

import threading

import pytest


class TestSessionIDUniquenessUnderConcurrency:
    def test_100_concurrent_start_session_yields_100_unique_ids(self):
        from core.rag_debugger import RAGDebugger

        dbg = RAGDebugger()
        dbg.config["enabled"] = True
        ids = []
        lock = threading.Lock()

        def runner():
            sid = dbg.start_session()
            with lock:
                ids.append(sid)

        threads = [threading.Thread(target=runner) for _ in range(100)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        assert len(ids) == 100
        assert len(set(ids)) == 100, (
            f"start_session collisions: {100 - len(set(ids))} duplicate IDs "
            "out of 100 concurrent calls"
        )

    def test_session_id_format_includes_uuid_suffix(self):
        from core.rag_debugger import RAGDebugger

        dbg = RAGDebugger()
        dbg.config["enabled"] = True
        sid = dbg.start_session()
        # Format: debug_{ms}_{uuid8}
        parts = sid.split("_")
        assert len(parts) >= 3, (
            f"session_id should be 'debug_<ms>_<uuid8>', got {sid!r}"
        )
        assert parts[0] == "debug"
        assert parts[-1].isalnum() and len(parts[-1]) >= 8, (
            "last segment must be a uuid hex slug for collision resistance"
        )
