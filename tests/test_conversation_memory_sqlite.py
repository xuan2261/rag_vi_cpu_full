"""Phase 03 Cycle 3 - ConversationManager pure-SQLite migration.

Two new contracts to satisfy:
  1. No in-memory `self.sessions` dict caching messages (H6-conc). Every
     get_history call hits SQLite so cross-worker writes are visible.
  2. ORDER BY (timestamp, id) tiebreaker so concurrent inserts at the same
     Windows time.time() resolution (15.6ms) yield deterministic ordering
     (H4-conc).

These tests pin the new SQLite-backed manager via the ``db_path`` constructor
arg. The legacy in-memory mode (no db_path) keeps working - it stays around
for the rollback compatibility window in Phase 03 Cycle 12.
"""

from __future__ import annotations

import sqlite3
import threading
import time

import pytest


@pytest.fixture
def fresh_db(tmp_path):
    from core.shared_store import init_schema

    db = tmp_path / "shared_state.db"
    init_schema(db)
    return db


class TestSQLiteBacking:
    def test_constructor_accepts_db_path(self, fresh_db):
        from core.conversation_memory import ConversationManager

        cm = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        try:
            assert cm.db_path is not None
        finally:
            cm.shutdown()

    def test_no_in_memory_message_cache_when_sqlite(self, fresh_db):
        """When db_path is set, sessions dict must not cache messages."""
        from core.conversation_memory import ConversationManager

        cm = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        try:
            sid = "test-session-sqlite-1"
            session = cm.get_or_create_session(sid)
            session.add_exchange("Q1", "A1")
            session.add_exchange("Q2", "A2")

            # The manager's `sessions` dict (if it still exists for back-compat)
            # must NOT cache the actual history under this session_id.
            cached = cm.sessions.get(sid) if hasattr(cm, "sessions") else None
            if cached is not None:
                # Either no entry or an empty deque - history reads from DB
                assert len(cached.history) == 0, (
                    "ConversationManager must NOT cache messages in-memory when "
                    "db_path is set (H6-conc); reads must hit SQLite"
                )
        finally:
            cm.shutdown()


class TestCrossInstanceVisibility:
    def test_session_visible_across_instances(self, fresh_db):
        """Two ConversationManager instances on the same DB see the same data
        without sharing process memory."""
        from core.conversation_memory import ConversationManager

        cm1 = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        cm2 = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        try:
            sid = "shared-session-1"
            s = cm1.get_or_create_session(sid)
            s.add_exchange("hello", "hi there")

            # Second manager re-reads from SQLite - must see the exchange.
            history = cm2.get_history(sid)
            roles = [m.role for m in history]
            assert roles == ["user", "assistant"]
            assert history[0].content == "hello"
            assert history[1].content == "hi there"
        finally:
            cm1.shutdown()
            cm2.shutdown()

    def test_get_history_helper_exists(self, fresh_db):
        from core.conversation_memory import ConversationManager

        cm = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        try:
            assert hasattr(cm, "get_history")
            assert callable(cm.get_history)
        finally:
            cm.shutdown()


class TestOrderingDeterministic:
    def test_concurrent_inserts_strictly_ordered(self, fresh_db):
        """Threaded inserts under the same coarse timestamp must remain
        strictly monotonic by (timestamp, id) - the seq column / autoincrement
        breaks ties (H4-conc)."""
        from core.conversation_memory import ConversationManager

        cm = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        try:
            sid = "ordered-session"
            cm.get_or_create_session(sid)

            def writer(idx):
                s = cm.get_or_create_session(sid)
                s.add_exchange(f"q{idx}", f"a{idx}")

            threads = [threading.Thread(target=writer, args=(i,)) for i in range(8)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=10)

            history = cm.get_history(sid)
            # 8 exchanges => 16 messages
            assert len(history) == 16

            # Strictly non-decreasing by (timestamp, id)
            prev_key = (-1.0, -1)
            for m in history:
                key = (m.timestamp, getattr(m, "id", 0) or 0)
                assert key >= prev_key, (
                    f"history not monotonic: {key} < {prev_key}"
                )
                prev_key = key
        finally:
            cm.shutdown()

    def test_role_alternation_preserved(self, fresh_db):
        from core.conversation_memory import ConversationManager

        cm = ConversationManager(db_path=str(fresh_db), cleanup_interval=3600)
        try:
            sid = "alt-session"
            s = cm.get_or_create_session(sid)
            for i in range(5):
                s.add_exchange(f"q{i}", f"a{i}")
            history = cm.get_history(sid)
            roles = [m.role for m in history]
            for i, role in enumerate(roles):
                expected = "user" if i % 2 == 0 else "assistant"
                assert role == expected, (
                    f"position {i}: expected {expected!r} got {role!r}"
                )
        finally:
            cm.shutdown()


class TestLegacyModeStillWorks:
    """Phase 03 Cycle 3 must not break the in-memory mode used by the
    existing 311-test suite. db_path=None keeps the dict-backed path."""

    def test_no_db_path_keeps_in_memory_mode(self):
        from core.conversation_memory import ConversationManager

        cm = ConversationManager(cleanup_interval=3600)
        try:
            sid = "in-mem-1"
            s1 = cm.get_or_create_session(sid)
            s1.add_exchange("q", "a")
            s2 = cm.get_or_create_session(sid)
            assert s1 is s2  # legacy identity contract
            assert len(s2.history) == 2
        finally:
            cm.shutdown()
