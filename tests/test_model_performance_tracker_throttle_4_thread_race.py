import pytest
import threading
import time
from pathlib import Path
from core.model_performance_tracker import ModelPerformanceTracker

def test_save_data_throttle_4_thread_race(tmp_path, monkeypatch):
    data_file = tmp_path / "model_performance.json"
    tracker = ModelPerformanceTracker(str(data_file))

    # We will patch core.model_performance_tracker._write_text_atomic
    # to count the actual number of file write executions.
    write_count = 0
    write_lock = threading.Lock()

    def mock_write_text_atomic(path, content):
        nonlocal write_count
        with write_lock:
            write_count += 1
        # No actual write needed for the mock to speed up, or write normally:
        from core.atomic_write import _write_text_atomic
        _write_text_atomic(path, content)

    monkeypatch.setattr("core.model_performance_tracker._write_text_atomic", mock_write_text_atomic)

    # Reset last save time to epoch
    tracker._last_save_at = 0.0

    # Start 4 threads calling save_data(force=False) 50 times in rapid succession
    # Since throttle is 1.0 second, only 1 write should pass the gate initially, 
    # and maybe at most 2-3 writes if time crosses the 1.0s boundary during execution.
    # But absolutely NOT 200 writes.
    def call_save():
        for _ in range(50):
            tracker.save_data(force=False)
            time.sleep(0.001)

    threads = [threading.Thread(target=call_save) for _ in range(4)]
    
    start_time = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    duration = time.perf_counter() - start_time

    # The entire loop should run in a fraction of a second (usually < 100ms)
    # With a 1.0s throttle, the first write will pass.
    # Subsequent calls within the 1.0s window must be blocked.
    # We assert that the write count is extremely low (typically exactly 1, but we allow <= 3 to be safe on slower machines)
    print(f"\n[THROTTLE] Spawned 4 threads calling save 200x total in {duration:.4f}s. Write count: {write_count}")
    assert write_count <= 3, f"Throttle failed! Redundant writes bypassed gate: {write_count}"
