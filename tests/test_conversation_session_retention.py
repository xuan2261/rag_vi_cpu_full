"""Phase 03 Cycle 9 — Conversation session retention (H5-conc).

Designated cleanup worker (env WORKER_INDEX=0, default 0 if unset) deletes
sessions idle longer than retention threshold AND their orphaned messages.
Non-cleanup workers (WORKER_INDEX != 0) skip cleanup to avoid contention.

This test pins:
  - should_run_cleanup() reads WORKER_INDEX env, returns True only when "0"
  - run_cleanup_pass(db_path, max_idle_seconds) deletes expired sessions and
    their messages atomically
  - Recent sessions are preserved
"""

from __future__ import annotations

import time

import pytest


@pytest.fixture
def fresh_db(tmp_path):
    from core.shared_store import init_schema

    db = tmp_path / "shared_state.db"
    init_schema(db)
    return db


class TestShouldRunCleanup:
    def test_default_is_cleanup_worker(self, monkeypatch):
        """If WORKER_INDEX is unset, default to 0 (this IS the cleanup worker)."""
        monkeypatch.delenv("WORKER_INDEX", raising=False)
        from core.conversation_cleanup import should_run_cleanup

        assert should_run_cleanup() is True

    def test_worker_zero_runs_cleanup(self, monkeypatch):
        monkeypatch.setenv("WORKER_INDEX", "0")
        from core.conversation_cleanup import should_run_cleanup

        assert should_run_cleanup() is True

    def test_other_workers_skip(self, monkeypatch):
        monkeypatch.setenv("WORKER_INDEX", "1")
        from core.conversation_cleanup import should_run_cleanup

        assert should_run_cleanup() is False

    def test_invalid_value_treated_as_non_cleanup(self, monkeypatch):
        """Any non-'0' value (including malformed) skips cleanup. Worker 0
        defaults to running cleanup; only an explicit non-zero opts out."""
        monkeypatch.setenv("WORKER_INDEX", "abc")
        from core.conversation_cleanup import should_run_cleanup

        assert should_run_cleanup() is False


class TestRunCleanupPass:
    def test_deletes_expired_sessions(self, fresh_db):
        from core.conversation_cleanup import run_cleanup_pass
        from core.conversation_memory import ConversationManager
        from core.shared_store import open_durable_connection

        cm = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        try:
            old = cm.get_or_create_session("expired-session-1")
            old.add_exchange("q", "a")
            new = cm.get_or_create_session("active-session-1")
            new.add_exchange("q", "a")

            # Backdate the old session's last_active by 2 hours
            now = time.time()
            conn = open_durable_connection(fresh_db)
            try:
                conn.execute(
                    "UPDATE conversation_sessions SET last_active=? "
                    "WHERE session_id=?",
                    (now - 7200, "expired-session-1"),
                )
                conn.commit()
            finally:
                conn.close()

            deleted = run_cleanup_pass(str(fresh_db), max_idle_seconds=1800)
            assert deleted >= 1

            conn = open_durable_connection(fresh_db)
            try:
                surviving = {
                    r[0]
                    for r in conn.execute(
                        "SELECT session_id FROM conversation_sessions"
                    )
                }
            finally:
                conn.close()
            assert "expired-session-1" not in surviving
            assert "active-session-1" in surviving
        finally:
            cm.shutdown()

    def test_deletes_orphan_messages(self, fresh_db):
        """When a session is cleaned up, its messages must be removed too —
        no orphan rows pointing at a deleted session_id."""
        from core.conversation_cleanup import run_cleanup_pass
        from core.conversation_memory import ConversationManager
        from core.shared_store import open_durable_connection

        cm = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        try:
            s = cm.get_or_create_session("orphan-test")
            s.add_exchange("q1", "a1")
            s.add_exchange("q2", "a2")

            now = time.time()
            conn = open_durable_connection(fresh_db)
            try:
                conn.execute(
                    "UPDATE conversation_sessions SET last_active=? "
                    "WHERE session_id=?",
                    (now - 7200, "orphan-test"),
                )
                conn.commit()
            finally:
                conn.close()

            run_cleanup_pass(str(fresh_db), max_idle_seconds=1800)

            conn = open_durable_connection(fresh_db)
            try:
                count = conn.execute(
                    "SELECT COUNT(*) FROM conversation_messages "
                    "WHERE session_id=?",
                    ("orphan-test",),
                ).fetchone()[0]
            finally:
                conn.close()
            assert count == 0, (
                "messages of deleted session must be removed too"
            )
        finally:
            cm.shutdown()

    def test_no_active_sessions_returns_zero(self, fresh_db):
        from core.conversation_cleanup import run_cleanup_pass

        deleted = run_cleanup_pass(str(fresh_db), max_idle_seconds=1800)
        assert deleted == 0

    def test_recent_session_not_deleted(self, fresh_db):
        from core.conversation_cleanup import run_cleanup_pass
        from core.conversation_memory import ConversationManager
        from core.shared_store import open_durable_connection

        cm = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        try:
            s = cm.get_or_create_session("recent")
            s.add_exchange("q", "a")
            run_cleanup_pass(str(fresh_db), max_idle_seconds=1800)
            conn = open_durable_connection(fresh_db)
            try:
                surviving = [
                    r[0] for r in conn.execute(
                        "SELECT session_id FROM conversation_sessions"
                    )
                ]
            finally:
                conn.close()
            assert "recent" in surviving
        finally:
            cm.shutdown()
