import pytest
import time
import sqlite3
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core.shared_store import init_schema
from core.model_state_store import set_current_model, get_worker_readiness

def _worker_mark_ready(db_path_str, kind, worker_idx, ready_at, signal_at):
    # This top-level function is pickleable on Windows for ProcessPoolExecutor
    from core.model_state_store import mark_worker_ready
    mark_worker_ready(db_path_str, kind, worker_index=worker_idx, ready_at=ready_at, signal_at=signal_at)

def test_two_workers_marking_ready_concurrently_both_persist(tmp_path):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    db_path_str = str(db_path)

    # 1. Set current model with a specific signal_at
    kind = "llm"
    signal_at = time.time()
    set_current_model(db_path, kind, "/models/gemma4", signal_at=signal_at)

    # 2. Spawn 4 worker processes concurrently marking themselves ready
    # We use ProcessPoolExecutor (not threads) to bypass GIL and simulate multi-worker deployment
    with ProcessPoolExecutor(max_workers=4) as executor:
        futures = []
        for i in range(4):
            # Each worker marks itself ready at a slightly different time
            ready_at = time.time() + i * 0.01
            f = executor.submit(_worker_mark_ready, db_path_str, kind, i, ready_at, signal_at)
            futures.append(f)
        
        # Wait for all workers to finish
        for f in futures:
            f.result()

    # 3. Read final readiness state. All 4 workers must persist.
    readiness = get_worker_readiness(db_path, kind)
    
    assert len(readiness) == 4, f"Readiness lost! Found only {list(readiness.keys())}"
    for i in range(4):
        assert str(i) in readiness
