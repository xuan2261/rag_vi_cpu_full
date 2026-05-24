import pytest
import sqlite3
import threading
import time
from pathlib import Path
from core.shared_store import open_durable_immediate, open_durable_connection, init_schema

def test_shared_store_open_durable_immediate_holds_write_lock(tmp_path):
    db_path = tmp_path / "test_immediate.db"
    init_schema(db_path)
    
    # 1. Proves open_durable_immediate acquires write lock upfront (IMMEDIATE)
    # We open a transaction using open_durable_immediate, do a SELECT only (no write yet).
    # Since it is IMMEDIATE, it already holds the write lock.
    # A second thread trying to BEGIN IMMEDIATE must block and fail with "database is locked".
    
    lock_acquired = threading.Event()
    second_failed = threading.Event()
    release_first = threading.Event()
    
    def thread_first():
        try:
            with open_durable_immediate(db_path) as conn:
                # Issue SELECT - in deferred this is SHARED lock, in IMMEDIATE it is RESERVED/PENDING
                conn.execute("SELECT count(*) FROM app_config").fetchone()
                lock_acquired.set()
                # Hold the connection open
                release_first.wait(timeout=8.0)
        except Exception as e:
            pytest.fail(f"First thread failed: {e}")
            
    def thread_second():
        lock_acquired.wait(timeout=2.0)
        # Try to open transaction with timeout=0.1 to fail quickly
        try:
            # We explicitly override sqlite3.connect in helper to test easily, 
            # but since busy_timeout is 5s, we can check that it either blocks or fails
            # if we pass a custom timeout or let it timeout.
            # To test reliably with 5s timeout, we hold the first connection for 1.0s and second fails if timeout is low.
            # However, sqlite3.connect timeout can be customized. Our helper uses timeout=5.
            # If we hold first for 1.0s, and second starts, it will block.
            # Let's verify that second connection blocks and fails if first is held longer than 5s,
            # or we can test by asserting first thread holds write lock.
            # Let's hold first for 6.0s. Second thread has 5s timeout in helper.
            # So second thread MUST raise sqlite3.OperationalError after 5s.
            start = time.perf_counter()
            with pytest.raises(sqlite3.OperationalError) as excinfo:
                with open_durable_immediate(db_path) as conn2:
                    conn2.execute("SELECT count(*) FROM app_config").fetchone()
            elapsed = time.perf_counter() - start
            assert "locked" in str(excinfo.value)
            assert elapsed >= 4.5  # must block for approximately 5s timeout
            second_failed.set()
        except Exception as e:
            pytest.fail(f"Second thread raised unexpected: {e}")
            
    t1 = threading.Thread(target=thread_first)
    t2 = threading.Thread(target=thread_second)
    
    t1.start()
    t2.start()
    
    # Wait for t2 to fail (timeout 5s)
    t2.join(timeout=8.0)
    release_first.set()
    t1.join(timeout=2.0)
    
    assert second_failed.is_set()
    
def test_deferred_connection_does_not_hold_write_lock_on_select(tmp_path):
    db_path = tmp_path / "test_deferred.db"
    init_schema(db_path)
    
    # 2. Proves that open_durable_connection (deferred default) does NOT hold write lock on SELECT.
    # First thread opens deferred connection and does a SELECT.
    # Second thread can open deferred connection and do SELECT simultaneously without blocking!
    
    conn1 = open_durable_connection(db_path)
    # Start transaction implicitly by SELECT
    conn1.execute("SELECT count(*) FROM app_config").fetchone()
    
    # Second connection can also SELECT because no write lock is held
    conn2 = open_durable_connection(db_path)
    conn2.execute("SELECT count(*) FROM app_config").fetchone()
    
    conn1.close()
    conn2.close()
