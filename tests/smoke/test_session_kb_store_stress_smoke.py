"""
Stress smoke test for SessionKBStore to verify thread safety and lack of exceptions under concurrent mutations.
"""

import threading
import time
import random
import numpy as np
import pytest
from core.session_kb_state import SessionKBStore
from core.kb_router import RoutingMode


def test_session_kb_store_stress():
    """Verify SessionKBStore safety with 50 threads doing intensive updates and cleanups concurrently."""
    # TTL set very small so elements expire rapidly and trigger cleanup activity
    store = SessionKBStore(ttl_minutes=1)
    store.ttl_seconds = 0.05  # 50ms TTL

    stop_event = threading.Event()
    errors = []

    def mutation_worker():
        while not stop_event.is_set():
            try:
                # Randomly pick an operation
                op = random.choice(["update", "cleanup", "get"])
                session_id = f"s{random.randint(0, 9)}"
                
                if op == "update":
                    emb = np.random.rand(384).astype(np.float32)
                    store.update(session_id, "default", RoutingMode.SILENT, emb)
                elif op == "cleanup":
                    store.cleanup_expired()
                elif op == "get":
                    store.get(session_id)
                
                # Small sleep to yield execution
                time.sleep(0.001)
            except Exception as e:
                errors.append(e)
                break

    threads = []
    # Spawn 50 concurrent worker threads
    for _ in range(50):
        t = threading.Thread(target=mutation_worker)
        threads.append(t)
        t.start()

    # Run the stress test for 3 seconds
    time.sleep(3.0)
    stop_event.set()

    for t in threads:
        t.join()

    # Assert no concurrent modification exceptions or deadlock occurred
    assert not errors, f"Exceptions occurred during SessionKBStore stress: {errors}"
    
    # Clean up at the end and check size is sane
    store.cleanup_expired()
    # Number of sessions should be <= 10 since we only used session IDs s0 to s9
    assert len(store._sessions) <= 10, f"Unexpected sessions count: {len(store._sessions)}"
