"""
Analytics buffered SQLite writer.

Phase 03 Cycle 5 - replaces the per-worker `_analytics_store: list` in
`routes/analytics.py` with a process-local buffer that flushes to
`analytics_events` every `flush_interval` seconds. On shutdown the buffer
drains so events captured in the last sub-flush window are not lost
(P3-conc).

Only redacted fields are persisted: event_type, question_hash, kb,
response_time, JSON payload. Raw user queries are NOT stored - upstream
callers must hash their question first.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, Optional, Union

from core.shared_store import open_telemetry_connection

PathLike = Union[str, os.PathLike]


class AnalyticsBuffer:
    """In-process event buffer with periodic SQLite flush.

    Thread-safe. One instance per worker process; the background thread
    drains the deque to `analytics_events` at `flush_interval` cadence.
    """

    def __init__(self, db_path: PathLike, flush_interval: float = 1.0) -> None:
        self.db_path = db_path
        self.flush_interval = max(0.05, float(flush_interval))
        self._buffer: Deque[Dict[str, Any]] = deque()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._flusher = threading.Thread(
            target=self._run, name="analytics-buffer-flush", daemon=True
        )
        self._flusher.start()

    def record(
        self,
        *,
        event_type: str,
        question_hash: Optional[str] = None,
        kb: Optional[str] = None,
        response_time: Optional[float] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Append one event to the buffer (non-blocking)."""
        evt = {
            "timestamp": time.time(),
            "event_type": event_type,
            "question_hash": question_hash,
            "kb": kb,
            "response_time": response_time,
            "payload": json.dumps(payload, ensure_ascii=False) if payload else None,
        }
        with self._lock:
            self._buffer.append(evt)

    def flush(self) -> int:
        """Drain the buffer into SQLite. Returns count of rows inserted."""
        with self._lock:
            pending = list(self._buffer)
            self._buffer.clear()
        if not pending:
            return 0

        conn = open_telemetry_connection(self.db_path)
        try:
            conn.executemany(
                "INSERT INTO analytics_events"
                "(timestamp, event_type, question_hash, kb, response_time, payload) "
                "VALUES (:timestamp, :event_type, :question_hash, :kb, "
                ":response_time, :payload)",
                pending,
            )
            conn.commit()
        finally:
            conn.close()
        return len(pending)

    def _run(self) -> None:
        while not self._stop.is_set():
            self._stop.wait(self.flush_interval)
            try:
                self.flush()
            except Exception:
                # Telemetry writes must never crash the worker.
                pass

    def shutdown(self) -> None:
        """Stop the background thread and drain remaining events."""
        self._stop.set()
        try:
            self._flusher.join(timeout=5)
        except Exception:
            pass
        try:
            self.flush()
        except Exception:
            pass
