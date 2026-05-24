import pytest
import sqlite3
import time
import threading
from pathlib import Path
from core.analytics_store import AnalyticsBuffer
from core.shared_store import init_schema

class MockConnection:
    def __init__(self, real_conn):
        self.real_conn = real_conn
        
    def __getattr__(self, name):
        return getattr(self.real_conn, name)
        
    def commit(self):
        raise sqlite3.OperationalError("database is locked")
        
    def close(self):
        return self.real_conn.close()

def test_shutdown_during_retry_returns_promptly(tmp_path, monkeypatch):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    
    buf = AnalyticsBuffer(db_path, flush_interval=0.01)
    
    # Mock open_telemetry_connection
    def mock_open(*args, **kwargs):
        from core.shared_store import open_telemetry_connection
        conn = open_telemetry_connection(*args, **kwargs)
        return MockConnection(conn)
        
    monkeypatch.setattr("core.analytics_store.open_telemetry_connection", mock_open)
    
    buf.record(event_type="test_event")
    time.sleep(0.05)
    
    start = time.perf_counter()
    buf.shutdown(deadline_s=2.0)
    elapsed = time.perf_counter() - start
    
    assert elapsed < 2.5, f"Shutdown took too long: {elapsed:.3f}s"
