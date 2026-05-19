"""Cross-worker model state propagation (Phase 03 Cycle 10 / H2-conc).

Backs FastAPI's model-switching workflow with a SQLite-backed
``model_state`` row + per-worker readiness map. Other workers see metadata
within the AppState 5s TTL window; the readiness map lets the /models
endpoint report ``workers_ready: N/M`` so clients can poll until every
worker has loaded the new model.

Schema (from shared_store):
    model_state(
        key                       TEXT PRIMARY KEY,   -- e.g. 'llm'
        value                     TEXT NOT NULL,      -- JSON {path,signal_at}
        updated_at                REAL,
        model_ready_at_per_worker TEXT                -- JSON {worker_idx: ready_at}
    )

Public surface:
    set_current_model(db_path, kind, path, *, signal_at)
    get_current_model(db_path, kind, *, ttl=5.0) -> Optional[dict]
    mark_worker_ready(db_path, kind, *, worker_index, ready_at)
    get_worker_readiness(db_path, kind) -> dict[str, float]
    workers_ready_count(db_path, kind, *, total_workers) -> str  ("2/4")
"""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Any, Dict, Optional, Union

from core.shared_store import open_durable_connection

PathLike = Union[str, os.PathLike]

_cache_lock = threading.Lock()
_cache: Dict[str, Dict[str, Any]] = {}


def _read_state_row(db_path: PathLike, kind: str) -> Optional[tuple]:
    conn = open_durable_connection(db_path)
    try:
        return conn.execute(
            "SELECT value, updated_at, model_ready_at_per_worker "
            "FROM model_state WHERE key=?",
            (kind,),
        ).fetchone()
    finally:
        conn.close()


def set_current_model(
    db_path: PathLike, kind: str, path: str, *, signal_at: float
) -> None:
    """Write the new model path and reset the per-worker readiness map.

    Resetting readiness on every set is intentional: old workers haven't
    loaded the new model yet, so their stale "ready" markers must clear.
    """
    value = json.dumps({"path": path, "signal_at": signal_at})
    conn = open_durable_connection(db_path)
    try:
        conn.execute(
            "INSERT INTO model_state(key, value, updated_at, "
            "model_ready_at_per_worker) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET "
            "value=excluded.value, "
            "updated_at=excluded.updated_at, "
            "model_ready_at_per_worker=excluded.model_ready_at_per_worker",
            (kind, value, signal_at, json.dumps({})),
        )
        conn.commit()
    finally:
        conn.close()
    with _cache_lock:
        _cache.pop(kind, None)


def get_current_model(
    db_path: PathLike, kind: str, *, ttl: float = 5.0
) -> Optional[Dict[str, Any]]:
    """Return {path, signal_at} or None. Caches the row for ``ttl`` seconds."""
    now = time.time()
    if ttl > 0:
        with _cache_lock:
            entry = _cache.get(kind)
            if entry and (now - entry["fetched_at"]) < ttl:
                return entry["value"]

    row = _read_state_row(db_path, kind)
    parsed: Optional[Dict[str, Any]]
    if row is None:
        parsed = None
    else:
        try:
            parsed = json.loads(row[0])
        except (TypeError, ValueError):
            parsed = None

    if ttl > 0:
        with _cache_lock:
            _cache[kind] = {"value": parsed, "fetched_at": now}
    return parsed


def mark_worker_ready(
    db_path: PathLike, kind: str, *, worker_index: int, ready_at: float
) -> None:
    """Record that ``worker_index`` finished loading the current model."""
    conn = open_durable_connection(db_path)
    try:
        row = conn.execute(
            "SELECT model_ready_at_per_worker FROM model_state WHERE key=?",
            (kind,),
        ).fetchone()
        readiness: Dict[str, float] = {}
        if row and row[0]:
            try:
                readiness = json.loads(row[0])
            except (TypeError, ValueError):
                readiness = {}
        readiness[str(worker_index)] = ready_at
        conn.execute(
            "UPDATE model_state SET model_ready_at_per_worker=? WHERE key=?",
            (json.dumps(readiness), kind),
        )
        conn.commit()
    finally:
        conn.close()
    with _cache_lock:
        _cache.pop(kind, None)


def get_worker_readiness(db_path: PathLike, kind: str) -> Dict[str, float]:
    row = _read_state_row(db_path, kind)
    if row is None or not row[2]:
        return {}
    try:
        return json.loads(row[2])
    except (TypeError, ValueError):
        return {}


def workers_ready_count(
    db_path: PathLike, kind: str, *, total_workers: int
) -> str:
    readiness = get_worker_readiness(db_path, kind)
    return f"{len(readiness)}/{total_workers}"


def reset_cache() -> None:
    """Test helper — clear the TTL cache."""
    with _cache_lock:
        _cache.clear()
