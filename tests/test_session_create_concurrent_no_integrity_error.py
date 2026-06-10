"""Concurrent first-touch of the SAME session_id must not raise an IntegrityError
(PRIMARY KEY clash from a check-then-act SELECT-then-INSERT). The session is NOT
pre-created here, so all workers race to create it."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

from core.shared_store import init_schema, open_durable_connection


def _worker_create(db_path_str, session_id):
    from core.conversation_memory import (
        get_conversation_manager,
        reset_conversation_manager,
    )

    reset_conversation_manager()
    mgr = get_conversation_manager(db_path=db_path_str)
    mgr.get_or_create_session(session_id)
    return True


def test_concurrent_same_session_first_touch_no_integrity_error(tmp_path):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    db_path_str = str(db_path)

    # No pre-create: every worker's first action is to create session "RACE".
    with ProcessPoolExecutor(max_workers=10) as executor:
        futures = [
            executor.submit(_worker_create, db_path_str, "RACE")
            for _ in range(10)
        ]
        # .result() re-raises any IntegrityError raised in a worker.
        for f in futures:
            assert f.result() is True

    conn = open_durable_connection(db_path)
    rows = conn.execute(
        "SELECT count(*) FROM conversation_sessions WHERE session_id='RACE'"
    ).fetchone()
    conn.close()
    assert rows[0] == 1, "expected exactly one session row after concurrent creation"
