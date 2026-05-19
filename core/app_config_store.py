"""
Multi-worker app_config primitives backed by shared_state.db.

Phase 03 Cycle 6 - replaces last-writer-wins JSON file mutation with a
single INSERT OR REPLACE per key. Each call is one atomic statement so
concurrent workers cannot interleave reads-and-writes into a corrupted
result.

The legacy `AppConfigManager` (json file) stays in place for the rollback
compatibility window in Phase 03 Cycle 12.
"""

from __future__ import annotations

import os
from typing import Optional, Union

from core.shared_store import open_durable_connection

PathLike = Union[str, os.PathLike]


def set_config_atomic(db_path: PathLike, key: str, value: str) -> None:
    """Atomically set `key=value` in the shared app_config table."""
    if not key:
        raise ValueError("key must be non-empty")
    if value is None:
        raise ValueError("value must be a string, not None")

    conn = open_durable_connection(db_path)
    try:
        conn.execute(
            "INSERT INTO app_config(key, value, updated_at) "
            "VALUES (?, ?, strftime('%s','now')) "
            "ON CONFLICT(key) DO UPDATE SET "
            "value=excluded.value, updated_at=excluded.updated_at",
            (key, value),
        )
        conn.commit()
    finally:
        conn.close()


def get_config(
    db_path: PathLike, key: str, default: Optional[str] = None
) -> Optional[str]:
    """Read the current value for `key`, or `default` if not set."""
    conn = open_durable_connection(db_path)
    try:
        row = conn.execute(
            "SELECT value FROM app_config WHERE key=?", (key,)
        ).fetchone()
    finally:
        conn.close()
    return row[0] if row is not None else default
