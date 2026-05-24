import pytest
import sqlite3
import threading
import time
from contextlib import contextmanager
from core.shared_store import init_schema, open_durable_connection, open_durable_immediate
from core.conversation_cleanup import run_cleanup_pass

class MockCleanupConnection:
    def __init__(self, real_conn, select_done, cleanup_can_resume):
        self.real_conn = real_conn
        self.select_done = select_done
        self.cleanup_can_resume = cleanup_can_resume
        
    def __getattr__(self, name):
        return getattr(self.real_conn, name)
        
    def execute(self, sql, *args, **kwargs):
        # Run the query first
        res = self.real_conn.execute(sql, *args, **kwargs)
        if "SELECT session_id" in sql:
            # Signal T2 that we have started transaction and run the SELECT
            self.select_done.set()
            # Wait for T2 to try writing and block
            self.cleanup_can_resume.wait(timeout=2.0)
        return res

    def close(self):
        return self.real_conn.close()

def test_cleanup_does_not_delete_session_reactivated_during_transaction(tmp_path, monkeypatch):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)

    # 1. Pre-create session s1 with last_active = t-1801 (expired)
    now = time.time()
    expired_time = now - 1801
    
    conn = open_durable_connection(db_path)
    conn.execute(
        "INSERT INTO conversation_sessions (session_id, created_at, last_active, metadata) "
        "VALUES (?, ?, ?, ?)",
        ("s1", expired_time, expired_time, "{}")
    )
    conn.commit()
    conn.close()

    # Events to coordinate threads
    select_done = threading.Event()
    cleanup_can_resume = threading.Event()
    t2_attempted = threading.Event()

    original_open = open_durable_immediate

    # Monkeypatch open_durable_immediate to intercept and pause after BEGIN IMMEDIATE
    @contextmanager
    def mock_open_durable_immediate(path, *args, **kwargs):
        with original_open(path, *args, **kwargs) as conn:
            # Wrap connection with a proxy that can intercept calls
            proxy = MockCleanupConnection(conn, select_done, cleanup_can_resume)
            yield proxy

    monkeypatch.setattr("core.conversation_cleanup.open_durable_immediate", mock_open_durable_immediate)

    # We will track if any exception occurs in threads
    t1_exc = []
    t2_exc = []

    def run_t1_cleanup():
        try:
            run_cleanup_pass(db_path, max_idle_seconds=1800)
        except Exception as e:
            t1_exc.append(e)

    def run_t2_reactivate():
        try:
            # Wait for T1 to enter transaction and run SELECT
            assert select_done.wait(timeout=2.0), "Timeout waiting for SELECT"
            
            # T2 attempts to write to the DB. Since T1 holds IMMEDIATE lock, this will block.
            t2_conn = open_durable_connection(db_path)
            try:
                # First, try with busy_timeout=50ms to verify that it is indeed blocked
                t2_conn.execute("PRAGMA busy_timeout=50")
                with pytest.raises(sqlite3.OperationalError) as exc_info:
                    t2_conn.execute(
                        "UPDATE conversation_sessions SET last_active = ? WHERE session_id = ?",
                        (time.time(), "s1")
                    )
                assert "database is locked" in str(exc_info.value)
            finally:
                t2_conn.close()
                
            t2_attempted.set()
        except Exception as e:
            t2_exc.append(e)
        finally:
            # Signal T1 that we are done with our blocked check, T1 can commit and close
            cleanup_can_resume.set()

    t1 = threading.Thread(target=run_t1_cleanup)
    t2 = threading.Thread(target=run_t2_reactivate)

    t1.start()
    t2.start()

    t1.join(timeout=3.0)
    t2.join(timeout=3.0)

    # Check for thread exceptions
    if t1_exc:
        raise t1_exc[0]
    if t2_exc:
        raise t2_exc[0]

    # After T1's transaction (cleanup) commits, the expired session is deleted.
    # But now T2 runs its actual reactivation post-cleanup
    conn = open_durable_connection(db_path)
    conn.execute(
        "INSERT OR IGNORE INTO conversation_sessions (session_id, created_at, last_active, metadata) "
        "VALUES (?, ?, ?, ?)",
        ("s1", time.time(), time.time(), "{}")
    )
    conn.execute(
        "INSERT INTO conversation_messages (session_id, role, content, timestamp) "
        "VALUES (?, ?, ?, ?)",
        ("s1", "user", "reactivated message", time.time())
    )
    conn.commit()

    # Assert s1 survives and message exists
    sess = conn.execute("SELECT session_id FROM conversation_sessions WHERE session_id='s1'").fetchone()
    msg = conn.execute("SELECT content FROM conversation_messages WHERE session_id='s1'").fetchone()
    conn.close()

    assert sess is not None
    assert sess[0] == "s1"
    assert msg is not None
    assert msg[0] == "reactivated message"
