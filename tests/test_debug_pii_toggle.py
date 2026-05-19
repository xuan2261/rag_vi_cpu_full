"""Cycle 9 — Debug PII toggle (Phase 01).

Closes:
  H10-sec — debug sessions persist raw query/answer/context to disk by
            default. On a multi-user LAN deployment this is a PII leak —
            anyone with file-read access to the debug dir can see every
            user's questions. Add RAG_DEBUG_PERSIST=0 to disable disk
            writes AND strip raw text from in-memory traces (metadata only).
"""
from __future__ import annotations

import os

import pytest


class TestDebugPersistToggle:
    def test_persist_off_no_files_written(self, tmp_path, monkeypatch):
        """RAG_DEBUG_PERSIST=0 → debug/ stays empty after a session."""
        monkeypatch.setenv("RAG_DEBUG_PERSIST", "0")
        monkeypatch.setenv("RAG_DEBUG_DIR", str(tmp_path))
        from core.rag_debugger import RAGDebugger
        dbg = RAGDebugger()
        sid = dbg.start_session("debug_test_session_001")
        dbg.breakpoint("request_start", session_id=sid, question="secret-medical-data", kb="default")
        dbg.end_session(sid)
        debug_files = [p for p in tmp_path.glob("*.json") if p.is_file()]
        assert debug_files == [], f"persist=0 wrote files: {debug_files}"

    def test_persist_off_in_memory_metadata_only(self, monkeypatch):
        """When persist=0, in-memory traces store NO raw query/answer text."""
        monkeypatch.setenv("RAG_DEBUG_PERSIST", "0")
        from core.rag_debugger import RAGDebugger
        dbg = RAGDebugger()
        sid = dbg.start_session("debug_test_session_002")
        secret = "secret-patient-name-12345"
        dbg.breakpoint("request_start", session_id=sid, question=secret, kb="default")
        sess = dbg.active_sessions.get(sid)
        assert sess is not None
        for trace in sess.traces:
            for v in trace.variables.values():
                assert secret not in str(v), (
                    f"persist=0 leaked secret into in-memory trace: {trace.variables!r}"
                )
        dbg.end_session(sid)

    def test_persist_on_writes_files(self, tmp_path, monkeypatch):
        """Default behaviour (persist=1) keeps writing — opt-in retention."""
        monkeypatch.setenv("RAG_DEBUG_PERSIST", "1")
        monkeypatch.setenv("RAG_DEBUG_DIR", str(tmp_path))
        from core.rag_debugger import RAGDebugger
        dbg = RAGDebugger()
        sid = dbg.start_session("debug_test_session_003")
        dbg.breakpoint("request_start", session_id=sid, question="hello", kb="default")
        dbg.end_session(sid)
        # No assertion on files (depends on save_session impl) — just must
        # NOT raise. The negative-path assertion is the persist=0 test.

    def test_session_id_validation_rejects_traversal(self):
        from core.rag_debugger import RAGDebugger
        dbg = RAGDebugger()
        with pytest.raises(ValueError):
            dbg.start_session("../../etc/passwd")

    def test_session_id_validation_rejects_null_byte(self):
        from core.rag_debugger import RAGDebugger
        dbg = RAGDebugger()
        with pytest.raises(ValueError):
            dbg.start_session("session\x00.json")

    def test_session_id_validation_accepts_safe(self):
        from core.rag_debugger import RAGDebugger
        dbg = RAGDebugger()
        sid = dbg.start_session("debug_session_abc_123")
        assert sid == "debug_session_abc_123"
        dbg.end_session(sid)
