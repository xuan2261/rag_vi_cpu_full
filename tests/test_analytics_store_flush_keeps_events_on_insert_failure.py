import pytest
import sqlite3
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

def test_flush_keeps_events_in_buffer_when_insert_raises(tmp_path, monkeypatch):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    
    buf = AnalyticsBuffer(db_path, flush_interval=100.0)
    
    for i in range(5):
        buf.record(event_type=f"event_{i}", kb="default", response_time=0.1)
        
    assert buf.get_stats()["buffer_size"] == 5
    
    # Mock open_telemetry_connection
    def mock_open(*args, **kwargs):
        from core.shared_store import open_telemetry_connection
        conn = open_telemetry_connection(*args, **kwargs)
        # Set stop event to simulate shutdown mid-retry, retaining events in buffer
        buf._stop.set()
        return MockConnection(conn)
        
    monkeypatch.setattr("core.analytics_store.open_telemetry_connection", mock_open)
    
    flushed_count = buf.flush()
    assert flushed_count == 0
    assert buf.get_stats()["buffer_size"] == 5
    buf.shutdown(deadline_s=1.0)
