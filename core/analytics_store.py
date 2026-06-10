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
import sqlite3
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, Optional, Union

from core.shared_store import open_telemetry_connection
from core.rag_logger import rag_logger
from core.atomic_write import _write_text_atomic

PathLike = Union[str, os.PathLike]


class AnalyticsBuffer:
    """In-process event buffer with periodic SQLite flush.

    Thread-safe. One instance per worker process; the background thread
    drains the deque to `analytics_events` at `flush_interval` cadence.
    """

    def __init__(self, db_path: PathLike, flush_interval: float = 1.0, maxlen: int = 10000) -> None:
        self.db_path = Path(db_path)
        self.flush_interval = max(0.05, float(flush_interval))
        self._buffer: Deque[Dict[str, Any]] = deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._flush_lock = threading.Lock()
        self._stop = threading.Event()
        
        self.UNFLUSHED_PATH = self.db_path.parent / "analytics_buffer.unflushed.jsonl"
        self._dropped_count = 0
        self._last_warn_time = 0.0
        
        # Restart Recovery: Replay unflushed events on startup
        self._recover_unflushed_events()

        self._flusher = threading.Thread(
            target=self._run, name="analytics-buffer-flush", daemon=True
        )
        self._flusher.start()

    def _recover_unflushed_events(self) -> None:
        if self.UNFLUSHED_PATH.exists():
            try:
                recovered = []
                with open(self.UNFLUSHED_PATH, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                recovered.append(json.loads(line))
                            except json.JSONDecodeError:
                                pass
                
                if recovered:
                    with self._lock:
                        for evt in recovered:
                            self._buffer.append(evt)
                    rag_logger.info("ANALYTICS", f"Recovered {len(recovered)} unflushed events from {self.UNFLUSHED_PATH}")
                
                # Rename the file to a timestamped recovered file for forensics
                ts = int(time.time())
                recovered_bak = self.UNFLUSHED_PATH.parent / f"analytics_buffer.recovered.{ts}.jsonl"
                try:
                    self.UNFLUSHED_PATH.rename(recovered_bak)
                except OSError:
                    try:
                        self.UNFLUSHED_PATH.unlink()
                    except OSError:
                        pass
            except Exception as e:
                rag_logger.warning("ANALYTICS", f"Failed to recover unflushed events: {e}")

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
            if len(self._buffer) >= self._buffer.maxlen:
                self._dropped_count += 1
                self._overflow_warn_throttled()
            self._buffer.append(evt)

    def _overflow_warn_throttled(self) -> None:
        now = time.time()
        if now - self._last_warn_time >= 60.0:
            self._last_warn_time = now
            rag_logger.warning("ANALYTICS", "Buffer overflow! Oldest telemetry events are being dropped.")

    def get_stats(self) -> dict:
        with self._lock:
            return {
                "buffer_size": len(self._buffer),
                "dropped": self._dropped_count,
            }

    def flush(self) -> int:
        """Drain the buffer into SQLite. Returns count of rows inserted."""
        with self._flush_lock:
            with self._lock:
                pending = list(self._buffer)
            if not pending:
                return 0

            MAX_RETRIES = 3
            BACKOFF_MS = [0, 50, 200, 800]
            attempts = 0
            last_exc = None

            while attempts < MAX_RETRIES:
                # Check shutdown signal mid-retry
                if self._stop.is_set() and attempts > 0:
                    return 0

                try:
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

                    # Successful commit: remove exactly the snapshotted items by
                    # identity. Events appended during the SQLite write (the
                    # buffer may have hit maxlen and evicted from the left) must
                    # not be popped just because the count matches.
                    pending_ids = {id(evt) for evt in pending}
                    with self._lock:
                        self._buffer = deque(
                            (evt for evt in self._buffer if id(evt) not in pending_ids),
                            maxlen=self._buffer.maxlen,
                        )
                    return len(pending)
                except sqlite3.OperationalError as e:
                    last_exc = e
                    attempts += 1
                    # Stop-aware backoff sleep
                    if self._stop.wait(BACKOFF_MS[attempts] / 1000.0):
                        return 0  # Shutdown signaled during backoff
                except Exception as e:
                    # Other non-retryable exceptions
                    last_exc = e
                    break

            # If we got here, retry loop has exhausted or failed
            with self._lock:
                self._dropped_count += len(pending)
                # Remove pending events from queue so they are dropped
                for _ in range(len(pending)):
                    if not self._buffer:
                        break
                    self._buffer.popleft()

            rag_logger.error(
                "ANALYTICS",
                f"Dropped {len(pending)} events after {MAX_RETRIES} retries due to persistent SQLite failure: {last_exc}"
            )
            return 0

    def _run(self) -> None:
        while not self._stop.is_set():
            self._stop.wait(self.flush_interval)
            try:
                self.flush()
            except Exception:
                # Telemetry writes must never crash the worker.
                pass

    def shutdown(self, deadline_s: float = 5.0) -> None:
        """Stop the background thread and drain remaining events with deadline."""
        self._stop.set()
        start = time.perf_counter()
        try:
            self._flusher.join(timeout=max(0.1, deadline_s))
        except Exception:
            pass
            
        # Bounded final flush attempt
        elapsed = time.perf_counter() - start
        remaining = max(0.1, deadline_s - elapsed)
        
        try:
            self.flush()
        except Exception as e:
            rag_logger.error("ANALYTICS", f"Failed final flush during shutdown: {e}")
            
        # If buffer is still non-empty (SQLite locked), persist leftovers to disk
        with self._lock:
            leftovers = list(self._buffer)
            
        if leftovers:
            try:
                content = "\n".join(json.dumps(e, ensure_ascii=False) for e in leftovers) + "\n"
                _write_text_atomic(self.UNFLUSHED_PATH, content)
                rag_logger.error("ANALYTICS", f"Persisted {len(leftovers)} unflushed events to {self.UNFLUSHED_PATH}")
                try:
                    os.chmod(self.UNFLUSHED_PATH, 0o600)
                except OSError:
                    pass
            except Exception as e:
                rag_logger.error("ANALYTICS", f"Failed to persist unflushed events to disk: {e}")
