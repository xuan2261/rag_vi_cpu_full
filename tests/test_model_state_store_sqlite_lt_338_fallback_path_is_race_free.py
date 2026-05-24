import pytest
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core.shared_store import init_schema
from core.model_state_store import set_current_model, get_worker_readiness

def _worker_mark_ready_fallback(db_path_str, kind, worker_idx, ready_at, signal_at):
    import sys
    # Patch SQLITE_HAS_JSON_SET to False in the child process's model_state_store module
    from core import model_state_store
    model_state_store.SQLITE_HAS_JSON_SET = False
    
    model_state_store.mark_worker_ready(
        db_path_str, kind, worker_index=worker_idx, ready_at=ready_at, signal_at=signal_at
    )

def test_sqlite_lt_338_fallback_path_is_race_free(tmp_path, monkeypatch):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    db_path_str = str(db_path)

    # 1. Patch parent scope just in case
    import core.model_state_store
    monkeypatch.setattr(core.model_state_store, "SQLITE_HAS_JSON_SET", False)

    # 2. Set current model
    kind = "llm"
    signal_at = time.time()
    set_current_model(db_path, kind, "/models/gemma4", signal_at=signal_at)

    # 3. Spawn 4 worker processes concurrently marking themselves ready on fallback path
    # In each process, SQLITE_HAS_JSON_SET is patched to False
    with ProcessPoolExecutor(max_workers=4) as executor:
        futures = []
        for i in range(4):
            ready_at = time.time() + i * 0.01
            f = executor.submit(_worker_mark_ready_fallback, db_path_str, kind, i, ready_at, signal_at)
            futures.append(f)
        
        for f in futures:
            f.result()

    # 4. Assert all 4 entries are preserved. RMW is race-free because of open_durable_immediate()'s write lock
    readiness = get_worker_readiness(db_path, kind)
    assert len(readiness) == 4, f"Readiness lost in fallback RMW! Got {readiness}"
    for i in range(4):
        assert str(i) in readiness
