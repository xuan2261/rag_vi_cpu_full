import pytest
import sqlite3
import logging
import time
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

def test_buffer_maxlen_drops_oldest_and_counts(tmp_path, monkeypatch, caplog):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    
    buf = AnalyticsBuffer(db_path, flush_interval=100.0, maxlen=100)
    
    # Mock open_telemetry_connection
    def mock_open(*args, **kwargs):
        from core.shared_store import open_telemetry_connection
        conn = open_telemetry_connection(*args, **kwargs)
        return MockConnection(conn)
        
    monkeypatch.setattr("core.analytics_store.open_telemetry_connection", mock_open)
    
    # Push 200 events
    with caplog.at_level(logging.WARNING):
        for i in range(200):
            buf.record(event_type=f"event_{i}")
            
    stats = buf.get_stats()
    assert stats["buffer_size"] == 100
    assert stats["dropped"] == 100
    
    warnings = [r.message for r in caplog.records if "Buffer overflow" in r.message]
    assert len(warnings) == 1
    
    buf.shutdown(deadline_s=1.0)
