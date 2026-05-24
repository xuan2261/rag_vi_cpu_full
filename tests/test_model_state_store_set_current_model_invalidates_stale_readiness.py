import pytest
import time
from pathlib import Path
from core.shared_store import init_schema
from core.model_state_store import set_current_model, mark_worker_ready, get_worker_readiness

def test_set_current_model_invalidates_stale_readiness(tmp_path):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)

    kind = "llm"
    model_path = "/models/gemma4"

    # 1. First model switch -> T0
    t0 = time.time()
    set_current_model(db_path, kind, model_path, signal_at=t0)

    # Worker 0 loads T0 successfully
    mark_worker_ready(db_path, kind, worker_index=0, ready_at=t0 + 5.0, signal_at=t0)

    # 2. Second model switch (reload or update) -> T1
    t1 = t0 + 10.0
    set_current_model(db_path, kind, model_path, signal_at=t1)

    # A slow Worker 1, still processing the old T0 load signal, reports readiness for T0
    mark_worker_ready(db_path, kind, worker_index=1, ready_at=t0 + 8.0, signal_at=t0)

    # 3. Verify readiness tracking
    # - Worker 0 is stale (its ready marker belongs to T0, current model is T1)
    # - Worker 1 is stale (its late ready marker belongs to T0, current model is T1)
    # Therefore, get_worker_readiness must return empty dict {}
    readiness = get_worker_readiness(db_path, kind)
    assert readiness == {}, f"Stale readiness not discarded! Got {readiness}"
    
    # 4. Now Worker 0 finishes loading T1
    mark_worker_ready(db_path, kind, worker_index=0, ready_at=t1 + 2.0, signal_at=t1)
    
    # Worker 0 should now be active, Worker 1 still stale
    readiness_updated = get_worker_readiness(db_path, kind)
    assert readiness_updated == {"0": t1 + 2.0}
