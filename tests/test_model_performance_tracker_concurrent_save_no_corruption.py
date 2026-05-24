import json
import pytest
import threading
import time
from pathlib import Path
from core.model_performance_tracker import ModelPerformanceTracker, ModelInfo

def test_save_data_during_concurrent_record_metric_no_runtime_error(tmp_path):
    data_file = tmp_path / "model_performance.json"
    tracker = ModelPerformanceTracker(str(data_file))

    # Register a model
    model_info = ModelInfo(
        name="Gemma",
        path="/models/gemma",
        type="llm",
        size_bytes=4 * 1024 * 1024 * 1024
    )
    model_id = tracker.register_model(model_info)

    # Thread logic: record metrics concurrently
    def record_loop():
        for i in range(200):
            tracker.record_metric(model_id, "response_time", 0.05 + (i * 0.001))
            # brief yield
            time.sleep(0.001)

    # Thread logic: save data concurrently
    stop_saving = threading.Event()
    def save_loop():
        while not stop_saving.is_set():
            # Call with force=True to bypass throttle and force writes
            tracker.save_data(force=True)
            time.sleep(0.01)

    # Start 8 recorder threads
    recorders = [threading.Thread(target=record_loop) for _ in range(8)]
    saver = threading.Thread(target=save_loop)

    for r in recorders:
        r.start()
    saver.start()

    # Wait for recorders
    for r in recorders:
        r.join()
        
    stop_saving.set()
    saver.join()

    # Final force save to flush remaining metrics
    tracker.save_data(force=True)

    # Verify the JSON file parses cleanly and contains metrics
    assert data_file.exists()
    with open(data_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    assert model_id in data["benchmarks"]
    metrics = data["benchmarks"][model_id]["metrics"]
    assert "response_time" in metrics
    # Since we kept max 1000, and wrote 1600 metrics, it should be capped at 1000
    assert len(metrics["response_time"]) == 1000


def test_save_data_concurrent_calls_do_not_truncate_file(tmp_path):
    data_file = tmp_path / "model_performance.json"
    tracker = ModelPerformanceTracker(str(data_file))
    
    # Register model and populate some metrics
    model_info = ModelInfo(
        name="Gemma",
        path="/models/gemma",
        type="llm",
        size_bytes=4 * 1024 * 1024 * 1024
    )
    model_id = tracker.register_model(model_info)
    for i in range(100):
        tracker.record_metric(model_id, "response_time", 0.1)

    # Force immediate save so file exists and has size
    tracker.save_data(force=True)
    assert data_file.exists()
    initial_size = data_file.stat().st_size
    assert initial_size > 0

    # Start 4 threads calling save_data(force=True) simultaneously
    # to stress test atomic write OS replacement (preventing file truncation / read-write races)
    def save_work():
        for _ in range(20):
            tracker.save_data(force=True)

    threads = [threading.Thread(target=save_work) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # File must still be intact and parsable
    with open(data_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    assert model_id in data["benchmarks"]
