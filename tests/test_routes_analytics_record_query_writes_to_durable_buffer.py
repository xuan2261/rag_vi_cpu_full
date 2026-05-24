import pytest
import time
import sqlite3
import hashlib
from pathlib import Path
from routes.analytics import record_query, get_analytics_buffer
from core.shared_store import init_schema
from core.config_values import get_config

def test_routes_analytics_record_query_writes_to_durable_buffer(tmp_path, monkeypatch):
    db_path = tmp_path / "data" / "shared_state.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    init_schema(db_path)
    
    # Configure DATA_DIR so get_analytics_buffer uses our tmp db
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    get_config().reset()
    
    # Reset buffer singleton for test isolation
    import routes.analytics
    routes.analytics._analytics_buffer = None
    
    # Record a query
    question = "Hải quân Việt Nam thành lập năm nào?"
    kb = "test_kb"
    response_time = 1.25
    
    record_query(
        question=question,
        kb=kb,
        response_time=response_time,
        num_sources=3,
        answer_length=120,
        session_id="session_123"
    )
    
    # Assert 1: In-memory store still has the record (dual-write backward compatibility)
    from routes.analytics import get_analytics_store
    store = get_analytics_store()
    assert len(store) >= 1
    assert store[-1]["question"] == question
    
    # Assert 2: AnalyticsBuffer has captured the event
    buf = get_analytics_buffer()
    stats = buf.get_stats()
    assert stats["buffer_size"] >= 1 or stats["dropped"] == 0
    
    # Clean shutdown of buffer so it flushes to SQLite
    buf.shutdown(deadline_s=2.0)
    
    # Assert 3: Row actually exists in underlying SQLite database
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.execute("SELECT * FROM analytics_events")
        rows = cur.fetchall()
        assert len(rows) == 1
        row = rows[0]
        # Schema: id, timestamp, event_type, question_hash, kb, response_time, payload
        assert row[2] == "rag_query"
        expected_hash = hashlib.sha256(question.encode("utf-8")).hexdigest()[:16]
        assert row[3] == expected_hash
        assert row[4] == kb
        assert row[5] == response_time
    finally:
        conn.close()
