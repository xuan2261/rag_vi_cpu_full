import pytest
import sqlite3
import threading
import time
from pathlib import Path
from core.analytics_store import AnalyticsBuffer
from core.shared_store import init_schema

def test_concurrent_record_during_flush_does_not_lose_either_call(tmp_path):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    
    # Large queue, flush interval 10ms in background loop
    buf = AnalyticsBuffer(db_path, flush_interval=0.01, maxlen=5000)
    
    # 10 threads call record() 100x each (1000 total events)
    threads = []
    def worker(worker_id):
        for i in range(100):
            buf.record(event_type=f"worker_{worker_id}_evt_{i}")
            time.sleep(0.002) # small delay to interleave with flush
            
    for i in range(10):
        t = threading.Thread(target=worker, args=(i,))
        threads.append(t)
        
    for t in threads:
        t.start()
        
    for t in threads:
        t.join()
        
    # Wait for background flusher to catch up
    time.sleep(0.5)
    
    # Final flush to drain any remaining events
    buf.flush()
    
    # Clean shutdown
    stats = buf.get_stats()
    buf.shutdown(deadline_s=1.0)
    
    # Verify: total events in DB + dropped count == 1000
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.execute("SELECT count(*) FROM analytics_events")
        db_count = cur.fetchone()[0]
        
        total_tracked = db_count + stats["dropped"]
        assert total_tracked == 1000, f"Lost events! DB={db_count}, Dropped={stats['dropped']}, Total={total_tracked} (expected 1000)"
    finally:
        conn.close()
