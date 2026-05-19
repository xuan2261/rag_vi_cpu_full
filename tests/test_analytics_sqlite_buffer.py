"""Phase 03 Cycle 5 - analytics SQLite buffered insert + shutdown flush.

`core.analytics_store.AnalyticsBuffer` accumulates events in a per-process
deque and flushes them to `analytics_events` every `flush_interval` seconds
via the telemetry connection. On shutdown (SIGTERM, app teardown) the
buffer must drain - events captured in the last sub-flush window must not
be lost (P3-conc).

Cross-instance visibility: an event written by buffer A (after flush) is
queryable by buffer B's `query_overview` from the same SQLite file - the
multi-worker invariant.
"""

from __future__ import annotations

import time

import pytest


@pytest.fixture
def fresh_db(tmp_path):
    from core.shared_store import init_schema

    db = tmp_path / "shared_state.db"
    init_schema(db)
    return db


class TestAnalyticsBufferContract:
    def test_module_exposes_class(self):
        from core.analytics_store import AnalyticsBuffer  # noqa: F401

    def test_record_and_flush_persists(self, fresh_db):
        from core.analytics_store import AnalyticsBuffer

        buf = AnalyticsBuffer(fresh_db, flush_interval=10.0)  # long interval, manual flush
        try:
            buf.record(
                event_type="ask",
                question_hash="hashA",
                kb="default",
                response_time=0.42,
                payload={"foo": "bar"},
            )
            buf.record(
                event_type="ask",
                question_hash="hashB",
                kb="default",
                response_time=0.55,
            )
            buf.flush()

            from core.shared_store import open_telemetry_connection

            conn = open_telemetry_connection(fresh_db)
            try:
                rows = conn.execute(
                    "SELECT event_type, question_hash, kb, response_time "
                    "FROM analytics_events ORDER BY id ASC"
                ).fetchall()
            finally:
                conn.close()

            assert len(rows) == 2
            assert {r[1] for r in rows} == {"hashA", "hashB"}
        finally:
            buf.shutdown()

    def test_shutdown_flushes_pending_events(self, fresh_db):
        """SIGTERM-equivalent: shutdown must drain in-memory buffer before
        the process exits (P3-conc)."""
        from core.analytics_store import AnalyticsBuffer

        buf = AnalyticsBuffer(fresh_db, flush_interval=10.0)
        buf.record(event_type="ask", question_hash="late", kb="default", response_time=1.0)
        # Do NOT call flush() - simulate process tear-down
        buf.shutdown()

        from core.shared_store import open_telemetry_connection

        conn = open_telemetry_connection(fresh_db)
        try:
            rows = conn.execute(
                "SELECT question_hash FROM analytics_events"
            ).fetchall()
        finally:
            conn.close()
        hashes = [r[0] for r in rows]
        assert "late" in hashes, (
            "shutdown must flush pending events; lost telemetry on tear-down"
        )

    def test_background_flush_eventually_persists(self, fresh_db):
        """If the buffer thread is running, events become queryable within
        ~flush_interval without an explicit flush() call."""
        from core.analytics_store import AnalyticsBuffer

        buf = AnalyticsBuffer(fresh_db, flush_interval=0.2)
        try:
            buf.record(event_type="ask", question_hash="bgflush", kb="kb1", response_time=0.1)
            time.sleep(0.6)  # 3x interval safety margin

            from core.shared_store import open_telemetry_connection

            conn = open_telemetry_connection(fresh_db)
            try:
                hashes = {
                    r[0]
                    for r in conn.execute("SELECT question_hash FROM analytics_events")
                }
            finally:
                conn.close()
            assert "bgflush" in hashes
        finally:
            buf.shutdown()


class TestCrossInstanceVisibility:
    def test_event_written_by_one_buffer_visible_to_another(self, fresh_db):
        from core.analytics_store import AnalyticsBuffer

        buf_a = AnalyticsBuffer(fresh_db, flush_interval=10.0)
        try:
            buf_a.record(
                event_type="ask",
                question_hash="hashX",
                kb="default",
                response_time=0.7,
            )
            buf_a.flush()
        finally:
            buf_a.shutdown()

        # Second buffer reads the same DB - simulating worker B
        from core.shared_store import open_telemetry_connection

        conn = open_telemetry_connection(fresh_db)
        try:
            rows = conn.execute(
                "SELECT question_hash, response_time FROM analytics_events"
            ).fetchall()
        finally:
            conn.close()
        assert ("hashX", 0.7) in rows


class TestRedaction:
    def test_no_raw_question_text_persisted(self, fresh_db):
        """Security requirement: only hashes go to analytics_events (P3-conc /
        plan §security). The buffer must reject raw question text or hash it."""
        from core.analytics_store import AnalyticsBuffer

        buf = AnalyticsBuffer(fresh_db, flush_interval=10.0)
        try:
            buf.record(
                event_type="ask",
                question_hash="abcd1234",
                kb="default",
                response_time=0.1,
            )
            buf.flush()

            from core.shared_store import open_telemetry_connection

            conn = open_telemetry_connection(fresh_db)
            try:
                cols = {
                    r[1] for r in conn.execute("PRAGMA table_info(analytics_events)")
                }
            finally:
                conn.close()
            assert "question" not in cols, (
                "analytics_events schema must NOT have a `question` column - "
                "only `question_hash` is allowed"
            )
            assert "question_hash" in cols
        finally:
            buf.shutdown()
