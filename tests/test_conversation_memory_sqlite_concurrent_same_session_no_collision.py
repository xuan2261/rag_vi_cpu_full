import pytest
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core.shared_store import init_schema, open_durable_connection

def _worker_add_exchange(db_path_str, session_id, user_msg, assistant_msg):
    # This top-level function is pickleable on Windows for ProcessPoolExecutor
    from core.conversation_memory import get_conversation_manager, reset_conversation_manager
    
    # Force reset manager to ensure we get a brand new instance in this process scope
    reset_conversation_manager()
    
    mgr = get_conversation_manager(db_path=db_path_str)
    sess = mgr.get_or_create_session(session_id)
    sess.add_exchange(user_msg, assistant_msg)

def test_N_processes_same_session_no_seq_collision(tmp_path):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    db_path_str = str(db_path)

    # 1. Pre-create the session to avoid any initialization contention in workers
    from core.conversation_memory import get_conversation_manager
    mgr = get_conversation_manager(db_path=db_path_str)
    mgr.get_or_create_session("S")
    
    # 2. Spawn 10 concurrent processes adding exchanges to session "S"
    # ProcessPoolExecutor bypasses GIL and stresses real multi-worker concurrency
    with ProcessPoolExecutor(max_workers=10) as executor:
        futures = []
        for i in range(10):
            user_msg = f"u{i}"
            asst_msg = f"a{i}"
            f = executor.submit(_worker_add_exchange, db_path_str, "S", user_msg, asst_msg)
            futures.append(f)
            
        for f in futures:
            f.result()

    # 3. Read final state and verify sequences
    conn = open_durable_connection(db_path)
    rows = conn.execute(
        "SELECT seq, role, content FROM conversation_messages WHERE session_id='S' ORDER BY seq ASC"
    ).fetchall()
    conn.close()

    # We wrote 10 exchanges = 20 messages.
    # Since they were run under open_durable_immediate() which serializes write transactions,
    # we should get exactly 20 unique sequences from 0 to 19!
    assert len(rows) == 20
    
    sequences = [r[0] for r in rows]
    # Check that sequence values are exactly [0, 1, 2, ..., 19] without duplicates
    assert sequences == list(range(20)), f"Sequence duplicate / collision found! Got: {sequences}"
    
    # Check each (user, assistant) pair has consecutive sequence
    for i in range(0, 20, 2):
        u_seq, u_role, u_content = rows[i]
        a_seq, a_role, a_content = rows[i+1]
        
        assert u_seq == i
        assert a_seq == i + 1
        assert u_role == "user"
        assert a_role == "assistant"
        
        # Verify content logic (user and assistant pair matched)
        u_idx = u_content[1:]
        a_idx = a_content[1:]
        assert u_idx == a_idx, f"Pair mismatch: User {u_content} paired with Assistant {a_content}"
