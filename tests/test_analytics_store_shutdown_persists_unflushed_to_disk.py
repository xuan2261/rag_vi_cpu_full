import pytest
import sqlite3
import json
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

def test_shutdown_persists_unflushed_and_replays_on_restart(tmp_path, monkeypatch):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    
    buf = AnalyticsBuffer(db_path, flush_interval=100.0)
    
    buf.record(event_type="test_1", kb="default")
    buf.record(event_type="test_2", kb="default")
    buf.record(event_type="test_3", kb="default")
    
    # Mock open_telemetry_connection
    def mock_open(*args, **kwargs):
        from core.shared_store import open_telemetry_connection
        conn = open_telemetry_connection(*args, **kwargs)
        return MockConnection(conn)
        
    monkeypatch.setattr("core.analytics_store.open_telemetry_connection", mock_open)
    
    unflushed_file = tmp_path / "analytics_buffer.unflushed.jsonl"
    assert not unflushed_file.exists()
    
    buf.shutdown(deadline_s=1.0)
    
    assert unflushed_file.exists()
    
    lines = unflushed_file.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 3
    parsed = [json.loads(line) for line in lines if line]
    assert parsed[0]["event_type"] == "test_1"
    assert parsed[1]["event_type"] == "test_2"
    assert parsed[2]["event_type"] == "test_3"
    
    # Restart Recovery
    monkeypatch.undo()
    
    buf2 = AnalyticsBuffer(db_path, flush_interval=100.0)
    
    assert buf2.get_stats()["buffer_size"] == 3
    assert not unflushed_file.exists()
    
    bak_files = list(tmp_path.glob("analytics_buffer.recovered.*.jsonl"))
    assert len(bak_files) == 1
    
    buf2.shutdown(deadline_s=1.0)
