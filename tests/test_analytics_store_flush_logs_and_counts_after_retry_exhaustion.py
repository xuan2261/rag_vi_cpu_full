import pytest
import sqlite3
import logging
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

def test_flush_logs_error_and_increments_counter_after_retry_exhaustion(tmp_path, monkeypatch, caplog):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    
    buf = AnalyticsBuffer(db_path, flush_interval=100.0)
    
    # Record 5 events
    for i in range(5):
        buf.record(event_type=f"event_{i}")
        
    # Mock open_telemetry_connection
    def mock_open(*args, **kwargs):
        from core.shared_store import open_telemetry_connection
        conn = open_telemetry_connection(*args, **kwargs)
        return MockConnection(conn)
        
    monkeypatch.setattr("core.analytics_store.open_telemetry_connection", mock_open)
    
    # Capture logs
    with caplog.at_level(logging.ERROR):
        flushed = buf.flush()
        
    assert flushed == 0
    assert buf.get_stats()["buffer_size"] == 0
    assert buf.get_stats()["dropped"] == 5
    
    errors = [r.message for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) > 0
    assert "Dropped 5 events after 3 retries" in errors[0]
    assert "database is locked" in errors[0]
    
    buf.shutdown(deadline_s=1.0)
