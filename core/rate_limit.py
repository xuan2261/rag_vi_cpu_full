"""
Atomic rate-limit primitives backed by shared_state.db.

Phase 03 Cycle 4 - replaces the in-process per-worker rate limiter with a
single SQL UPDATE...WHERE last_call < (now - window) operation. The
returned rowcount distinguishes winners (1) from losers (0), so under
multi-worker contention exactly one caller is granted the slot.

Telemetry connection is intentional: rate-limit records are replayable
(worst case: an extra request slips through after a crash window) so
synchronous=NORMAL is fine.
"""

from __future__ import annotations

import logging
import os
import sqlite3
from typing import Union

from core.shared_store import open_telemetry_connection

_log = logging.getLogger(__name__)
PathLike = Union[str, os.PathLike]


def try_acquire_rate_limit(
    db_path: PathLike,
    key: str,
    *,
    now: float,
    window: float,
) -> bool:
    """Attempt to acquire the rate-limit slot identified by `key`.

    Returns True iff this caller wins the slot atomically. On the first call
    for a given key, the row is seeded and granted. Subsequent calls within
    `window` seconds are denied; calls after the window are granted via a
    single atomic UPDATE so concurrent contenders see rowcount==1 for
    exactly one of them (H3-conc).
    """
    if not key:
        return False
    if window < 0:
        raise ValueError(f"window must be non-negative, got {window}")

    conn = None
    try:
        conn = open_telemetry_connection(db_path)
        # Atomic update: only succeeds if last_call is strictly older than
        # (now - window). Concurrent UPDATE statements are serialised by
        # SQLite's writer lock; exactly one rowcount==1 wins.
        cur = conn.execute(
            "UPDATE rate_limits SET last_call=?, count=count+1 "
            "WHERE key=? AND last_call < ?",
            (now, key, now - window),
        )
        if cur.rowcount == 1:
            conn.commit()
            return True

        # No row updated. Either the key is brand new (no row exists) or a
        # competing worker has already updated last_call within the window.
        # Try to seed atomically with INSERT OR IGNORE; if a row exists we
        # are deny-cased.
        cur = conn.execute(
            "INSERT OR IGNORE INTO rate_limits(key, last_call, count) "
            "VALUES (?, ?, 1)",
            (key, now),
        )
        if cur.rowcount == 1:
            conn.commit()
            return True

        return False
    except sqlite3.OperationalError as exc:
        _log.warning("Rate-limit SQLite operational error for key=%r: %s", key, exc)
        return False
    finally:
        if conn is not None:
            try:
                if conn.in_transaction:
                    conn.rollback()
            finally:
                conn.close()
