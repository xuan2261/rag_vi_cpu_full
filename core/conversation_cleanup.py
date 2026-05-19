"""Conversation session retention cleanup (Phase 03 Cycle 9 / H5-conc).

Designated cleanup worker (env ``WORKER_INDEX=0``, default 0 if unset)
deletes idle conversation sessions and their messages from
``shared_state.db``. Other workers (WORKER_INDEX != 0) skip cleanup so
SQLite contention stays low under multi-worker deployment.

Public surface:
- ``should_run_cleanup() -> bool``
- ``run_cleanup_pass(db_path, max_idle_seconds) -> int``
"""

from __future__ import annotations

import logging
import os
import time
from typing import Union

from core.shared_store import open_durable_connection

logger = logging.getLogger(__name__)

PathLike = Union[str, os.PathLike]


def should_run_cleanup() -> bool:
    """True iff this worker is the designated cleanup worker.

    Reads ``WORKER_INDEX`` env var. Default (unset) is treated as 0 — the
    cleanup worker. Any non-"0" value (including malformed strings) opts
    the worker out, matching the plan's H5-conc contract.
    """
    raw = os.environ.get("WORKER_INDEX")
    if raw is None or raw == "":
        return True
    return raw.strip() == "0"


def run_cleanup_pass(db_path: PathLike, max_idle_seconds: int = 1800) -> int:
    """Delete sessions idle longer than ``max_idle_seconds`` and their messages.

    Returns the number of sessions deleted. Idempotent — safe to call repeatedly.
    """
    cutoff = time.time() - max_idle_seconds
    conn = open_durable_connection(db_path)
    try:
        expired = [
            r[0]
            for r in conn.execute(
                "SELECT session_id FROM conversation_sessions "
                "WHERE last_active < ?",
                (cutoff,),
            )
        ]
        if not expired:
            return 0

        # Delete messages first (no FK cascade in current schema), then sessions.
        conn.executemany(
            "DELETE FROM conversation_messages WHERE session_id=?",
            [(sid,) for sid in expired],
        )
        conn.executemany(
            "DELETE FROM conversation_sessions WHERE session_id=?",
            [(sid,) for sid in expired],
        )
        conn.commit()
        logger.info("cleanup: removed %d expired conversation sessions", len(expired))
        return len(expired)
    finally:
        conn.close()
