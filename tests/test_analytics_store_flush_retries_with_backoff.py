import pytest
import sqlite3
import time
import threading
from pathlib import Path
from core.analytics_store import AnalyticsBuffer
from core.shared_store import init_schema

class MockConnection:
    def __init__(self, real_conn, fail_count=0):
        self.real_conn = real_conn
        self.fail_count = fail_count
        self.calls = 0
        
    def __getattr__(self, name):
        return getattr(self.real_conn, name)
        
    def commit(self):
        self.calls += 1
        if self.calls <= self.fail_count:
            raise sqlite3.OperationalError("database is locked")
        return self.real_conn.commit()
        
    def close(self):
        return self.real_conn.close()

def test_flush_retries_three_times_with_exponential_backoff(tmp_path, monkeypatch):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    
    buf = AnalyticsBuffer(db_path, flush_interval=100.0)
    buf.record(event_type="test_event", kb="default", response_time=0.1)
    
    # We want to fail twice, then succeed
    commit_tracker = {"calls": 0}
    def mock_open(*args, **kwargs):
        from core.shared_store import open_telemetry_connection
        conn = open_telemetry_connection(*args, **kwargs)
        
        class CustomMockConn(MockConnection):
            def commit(self):
                commit_tracker["calls"] += 1
                if commit_tracker["calls"] <= 2:
                    raise sqlite3.OperationalError("database is locked")
                return self.real_conn.commit()
                
        return CustomMockConn(conn)
        
    monkeypatch.setattr("core.analytics_store.open_telemetry_connection", mock_open)
    
    start = time.perf_counter()
    flushed = buf.flush()
    elapsed = time.perf_counter() - start
    
    assert flushed == 1
    assert commit_tracker["calls"] == 3
    assert elapsed >= 0.20
    assert buf.get_stats()["buffer_size"] == 0
    buf.shutdown(deadline_s=1.0)

def test_flush_returns_promptly_when_stop_set_during_retry_sleep(tmp_path, monkeypatch):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    
    buf = AnalyticsBuffer(db_path, flush_interval=100.0)
    buf.record(event_type="test_event", kb="default", response_time=0.1)
    
    def mock_open(*args, **kwargs):
        from core.shared_store import open_telemetry_connection
        conn = open_telemetry_connection(*args, **kwargs)
        return MockConnection(conn, fail_count=100) # fail forever
        
    monkeypatch.setattr("core.analytics_store.open_telemetry_connection", mock_open)
    
    flush_status = {"done": False, "result": None}
    def run_flush():
        flush_status["result"] = buf.flush()
        flush_status["done"] = True
        
    t = threading.Thread(target=run_flush)
    start = time.perf_counter()
    t.start()
    
    time.sleep(0.03)
    buf._stop.set()
    
    t.join(timeout=1.0)
    elapsed = time.perf_counter() - start
    
    assert flush_status["done"]
    assert flush_status["result"] == 0
    assert elapsed < 0.25
    buf.shutdown(deadline_s=1.0)
