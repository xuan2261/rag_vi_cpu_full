"""SQLite-backed model performance metrics (Phase 03 Cycle 13).

Replaces the per-worker ``model_performance.json`` store. All workers
INSERT into ``model_metrics`` and aggregation runs in SQL so concurrent
writers don't corrupt each other's stats.

Public surface:
    record_metric(db_path, *, model_id, metric_type, value,
                  context=None, timestamp=None)
    get_recent_samples(db_path, model_id, metric_type, *, limit=100)
    get_aggregate(db_path, model_id, metric_type, *, hours=24)
        -> {count, avg, p50, p95, last_seen}
"""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List, Optional, Union

from core.shared_store import open_telemetry_connection, open_durable_connection

PathLike = Union[str, os.PathLike]


def record_metric(
    db_path: PathLike,
    *,
    model_id: str,
    metric_type: str,
    value: float,
    context: Optional[Dict[str, Any]] = None,
    timestamp: Optional[float] = None,
) -> None:
    """Insert a metric sample.

    Uses the telemetry (synchronous=NORMAL) connection — these rows are
    replayable load data, not a source of truth.
    """
    ts = timestamp if timestamp is not None else time.time()
    ctx_json = json.dumps(context) if context else None
    conn = open_telemetry_connection(db_path)
    try:
        conn.execute(
            "INSERT INTO model_metrics(model_id, metric_type, value, "
            "timestamp, context) VALUES (?, ?, ?, ?, ?)",
            (model_id, metric_type, float(value), ts, ctx_json),
        )
        conn.commit()
    finally:
        conn.close()


def get_recent_samples(
    db_path: PathLike,
    model_id: str,
    metric_type: str,
    *,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    conn = open_durable_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT value, timestamp, context FROM model_metrics "
            "WHERE model_id=? AND metric_type=? "
            "ORDER BY timestamp DESC, id DESC LIMIT ?",
            (model_id, metric_type, limit),
        ).fetchall()
    finally:
        conn.close()
    out = []
    for value, ts, ctx in rows:
        out.append({
            "value": value,
            "timestamp": ts,
            "context": json.loads(ctx) if ctx else None,
        })
    return out


def _percentile(sorted_values: List[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    idx = int(round((pct / 100.0) * (len(sorted_values) - 1)))
    idx = max(0, min(idx, len(sorted_values) - 1))
    return sorted_values[idx]


def get_aggregate(
    db_path: PathLike,
    model_id: str,
    metric_type: str,
    *,
    hours: int = 24,
) -> Dict[str, Any]:
    """Return {count, avg, p50, p95, last_seen} over the last ``hours``.

    Percentiles are computed in Python (SQLite has no percentile_cont).
    For tail latency at scale, swap to a streaming HDR estimator later.
    """
    cutoff = time.time() - hours * 3600
    conn = open_durable_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT value, timestamp FROM model_metrics "
            "WHERE model_id=? AND metric_type=? AND timestamp >= ? "
            "ORDER BY value ASC",
            (model_id, metric_type, cutoff),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return {
            "count": 0,
            "avg": 0.0,
            "p50": 0.0,
            "p95": 0.0,
            "last_seen": None,
        }

    values = [r[0] for r in rows]
    last_seen = max(r[1] for r in rows)
    return {
        "count": len(values),
        "avg": sum(values) / len(values),
        "p50": _percentile(values, 50),
        "p95": _percentile(values, 95),
        "last_seen": last_seen,
    }
