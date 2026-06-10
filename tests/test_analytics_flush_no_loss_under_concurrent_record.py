"""Events recorded WHILE a flush is mid-write must not be silently lost. The
buffer drains by item identity, not by raw count, so late appends survive even
when the buffer is at capacity during the SQLite write."""
from __future__ import annotations

import core.analytics_store as analytics_store
from core.analytics_store import AnalyticsBuffer
from core.shared_store import init_schema


def test_record_during_flush_is_not_lost(tmp_path, monkeypatch):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)

    buf = AnalyticsBuffer(db_path, flush_interval=999, maxlen=10)

    # Fill the buffer to capacity with the events that the flush will snapshot.
    for i in range(10):
        buf.record(event_type=f"pending_{i}")

    real_open = analytics_store.open_telemetry_connection
    injected = {"done": False}

    def _open_and_inject(path):
        # Simulate concurrent record() calls landing mid-write, at capacity.
        if not injected["done"]:
            injected["done"] = True
            for j in range(5):
                buf.record(event_type=f"late_{j}")
        return real_open(path)

    monkeypatch.setattr(analytics_store, "open_telemetry_connection", _open_and_inject)

    buf.flush()
    # Drain whatever survived into the DB.
    monkeypatch.setattr(analytics_store, "open_telemetry_connection", real_open)
    buf.flush()
    buf.shutdown(deadline_s=1.0)

    import sqlite3
    conn = sqlite3.connect(str(db_path))
    try:
        rows = {r[0] for r in conn.execute("SELECT event_type FROM analytics_events")}
    finally:
        conn.close()

    late = {f"late_{j}" for j in range(5)}
    assert late <= rows, f"late events lost during flush: {late - rows}"
