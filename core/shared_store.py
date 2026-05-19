"""
Shared multi-worker SQLite store.

Phase 03 - replaces per-worker singletons (conversation memory, analytics,
rate limits, model state, prompt manager) with a single SQLite database in
WAL mode that all uvicorn workers read and write.

Two connection types are exposed:
  * open_durable_connection  - synchronous=FULL.  Use for user-facing
    state where data loss is unacceptable (conversation messages, app
    config, model state).
  * open_telemetry_connection - synchronous=NORMAL. Use for replayable
    telemetry (analytics, rate limits, model metrics, reload signals).

Both share WAL journal mode and a 5s busy_timeout. The schema is
idempotent - init_schema is safe to call repeatedly.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Union

# Schema version owned by the application binary. If a database file carries
# a strictly higher PRAGMA user_version, the binary is forward-incompatible
# and must refuse to open it.
APP_SCHEMA_VERSION = 1

PathLike = Union[str, os.PathLike]


_SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS app_config (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at REAL NOT NULL DEFAULT (strftime('%s','now'))
);

CREATE TABLE IF NOT EXISTS conversation_sessions (
    session_id  TEXT PRIMARY KEY,
    created_at  REAL NOT NULL,
    last_active REAL NOT NULL,
    metadata    TEXT
);

CREATE TABLE IF NOT EXISTS conversation_messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role       TEXT NOT NULL,
    content    TEXT NOT NULL,
    timestamp  REAL NOT NULL,
    seq        INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (session_id) REFERENCES conversation_sessions(session_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS analytics_events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp     REAL NOT NULL,
    event_type    TEXT NOT NULL,
    question_hash TEXT,
    kb            TEXT,
    response_time REAL,
    payload       TEXT
);

CREATE TABLE IF NOT EXISTS rate_limits (
    key       TEXT PRIMARY KEY,
    last_call REAL NOT NULL DEFAULT 0,
    count     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS model_metrics (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    model_id    TEXT NOT NULL,
    metric_type TEXT NOT NULL,
    value       REAL NOT NULL,
    timestamp   REAL NOT NULL,
    context     TEXT
);

CREATE TABLE IF NOT EXISTS model_state (
    key                          TEXT PRIMARY KEY,
    value                        TEXT NOT NULL,
    updated_at                   REAL NOT NULL DEFAULT (strftime('%s','now')),
    model_ready_at_per_worker    TEXT
);

CREATE TABLE IF NOT EXISTS reload_signals (
    component TEXT PRIMARY KEY,
    signal_at REAL NOT NULL,
    payload   TEXT
);

CREATE INDEX IF NOT EXISTS idx_sessions_last_active
    ON conversation_sessions(last_active);
CREATE INDEX IF NOT EXISTS idx_messages_session_seq
    ON conversation_messages(session_id, seq);
CREATE INDEX IF NOT EXISTS idx_analytics_timestamp
    ON analytics_events(timestamp);
CREATE INDEX IF NOT EXISTS idx_rate_limits_key
    ON rate_limits(key);
"""


def check_db_location(path: PathLike) -> None:
    """Reject UNC / network share paths. WAL mode requires local NTFS."""
    p = str(path)
    if p.startswith("\\\\") or p.startswith("//"):
        raise RuntimeError(
            f"shared_state.db must live on a local disk (NTFS), not a UNC/network "
            f"share - got {p!r}. WAL mode is unsafe across SMB."
        )


def _set_pragmas(conn: sqlite3.Connection, *, synchronous: int) -> None:
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute(f"PRAGMA synchronous={synchronous}")
    conn.execute("PRAGMA wal_autocheckpoint=2000")
    conn.execute("PRAGMA foreign_keys=ON")


def _check_user_version(conn: sqlite3.Connection, app_max_version: int) -> None:
    db_version = conn.execute("PRAGMA user_version").fetchone()[0]
    if db_version > app_max_version:
        raise RuntimeError(
            f"shared_state.db has user_version={db_version} but this binary "
            f"only supports up to {app_max_version}. Refusing to open."
        )


def open_durable_connection(
    path: PathLike,
    *,
    app_max_version: int = APP_SCHEMA_VERSION,
) -> sqlite3.Connection:
    """Open a connection with synchronous=FULL for user-facing data."""
    check_db_location(path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=5)
    _set_pragmas(conn, synchronous=2)
    _check_user_version(conn, app_max_version)
    return conn


def open_telemetry_connection(
    path: PathLike,
    *,
    app_max_version: int = APP_SCHEMA_VERSION,
) -> sqlite3.Connection:
    """Open a connection with synchronous=NORMAL for replayable telemetry."""
    check_db_location(path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=5)
    _set_pragmas(conn, synchronous=1)
    _check_user_version(conn, app_max_version)
    return conn


def init_schema(path: PathLike) -> None:
    """Idempotently create tables, indexes, and pin user_version."""
    check_db_location(path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=5)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.executescript(_SCHEMA_DDL)
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        if current < APP_SCHEMA_VERSION:
            conn.execute(f"PRAGMA user_version = {APP_SCHEMA_VERSION}")
        conn.commit()
    finally:
        conn.close()
