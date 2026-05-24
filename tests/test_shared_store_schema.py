"""Phase 03 Cycle 1 — shared_state.db schema + per-table durability connections.

`core.shared_store` must expose two connection openers:
  * open_durable_connection(path)   → synchronous=FULL  (user-facing data)
  * open_telemetry_connection(path) → synchronous=NORMAL (replayable telemetry)

Both share WAL mode + 5s busy_timeout. init_schema is idempotent and seeds
PRAGMA user_version=1 plus the indexes the plan spells out.
"""

from __future__ import annotations

import os
import sqlite3

import pytest


@pytest.fixture
def tmp_db_path(tmp_path):
    db = tmp_path / "shared_state.db"
    return db


class TestSharedStorePragmas:
    def test_durable_connection_pragmas(self, tmp_db_path):
        from core.shared_store import init_schema, open_durable_connection

        init_schema(tmp_db_path)
        conn = open_durable_connection(tmp_db_path)
        try:
            jm = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
            assert jm == "wal", f"durable connection journal_mode={jm}"
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
            # synchronous: 0=OFF, 1=NORMAL, 2=FULL, 3=EXTRA
            assert conn.execute("PRAGMA synchronous").fetchone()[0] == 2
            assert conn.execute("PRAGMA user_version").fetchone()[0] >= 1
        finally:
            conn.close()

    def test_telemetry_connection_synchronous_normal(self, tmp_db_path):
        from core.shared_store import init_schema, open_telemetry_connection

        init_schema(tmp_db_path)
        conn = open_telemetry_connection(tmp_db_path)
        try:
            jm = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
            assert jm == "wal"
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
            assert conn.execute("PRAGMA synchronous").fetchone()[0] == 1
        finally:
            conn.close()


class TestSharedStoreSchema:
    def test_init_schema_idempotent(self, tmp_db_path):
        from core.shared_store import init_schema

        init_schema(tmp_db_path)
        init_schema(tmp_db_path)  # No error on second invocation

    def test_required_tables_exist(self, tmp_db_path):
        from core.shared_store import init_schema, open_durable_connection

        init_schema(tmp_db_path)
        conn = open_durable_connection(tmp_db_path)
        try:
            tables = {
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        finally:
            conn.close()
        expected = {
            "app_config",
            "conversation_sessions",
            "conversation_messages",
            "analytics_events",
            "rate_limits",
            "model_metrics",
            "model_state",
            "reload_signals",
        }
        missing = expected - tables
        assert not missing, f"missing tables: {missing}"

    def test_required_indexes_exist(self, tmp_db_path):
        from core.shared_store import init_schema, open_durable_connection

        init_schema(tmp_db_path)
        conn = open_durable_connection(tmp_db_path)
        try:
            indexes = {
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='index'"
                )
            }
        finally:
            conn.close()
        expected = {
            "idx_sessions_last_active",
            "idx_messages_session_seq",
            "idx_analytics_timestamp",
            "idx_rate_limits_key",
        }
        missing = expected - indexes
        assert not missing, f"missing indexes: {missing}"

    def test_conversation_messages_has_seq_column(self, tmp_db_path):
        """ORDER BY (timestamp, id) tiebreaker is the contract; seq column must
        exist for explicit ordering in append paths (H4-conc)."""
        from core.shared_store import init_schema, open_durable_connection

        init_schema(tmp_db_path)
        conn = open_durable_connection(tmp_db_path)
        try:
            cols = {
                r[1]
                for r in conn.execute("PRAGMA table_info(conversation_messages)")
            }
        finally:
            conn.close()
        for required in ("id", "session_id", "role", "content", "timestamp", "seq"):
            assert required in cols, f"conversation_messages missing column: {required}"


class TestDbVersionGuard:
    def test_db_version_mismatch_refuses_open(self, tmp_db_path):
        """If db user_version > app_max_version, opening must refuse."""
        from core.shared_store import init_schema, open_durable_connection

        init_schema(tmp_db_path)
        conn = open_durable_connection(tmp_db_path)
        try:
            conn.execute("PRAGMA user_version = 99")
            conn.commit()
        finally:
            conn.close()

        with pytest.raises(RuntimeError, match=r"version|user_version"):
            open_durable_connection(tmp_db_path, app_max_version=1)

    def test_db_version_at_or_below_app_max_opens(self, tmp_db_path):
        from core.shared_store import init_schema, open_durable_connection, APP_SCHEMA_VERSION

        init_schema(tmp_db_path)
        # user_version was set to APP_SCHEMA_VERSION by init_schema
        conn = open_durable_connection(tmp_db_path, app_max_version=APP_SCHEMA_VERSION)
        conn.close()


class TestDbLocationCheck:
    def test_check_db_location_rejects_unc(self):
        from core.shared_store import check_db_location

        with pytest.raises(RuntimeError, match=r"UNC|network|local"):
            check_db_location("\\\\server\\share\\shared_state.db")

    def test_check_db_location_rejects_forward_slash_unc(self):
        from core.shared_store import check_db_location

        with pytest.raises(RuntimeError, match=r"UNC|network|local"):
            check_db_location("//server/share/shared_state.db")

    def test_check_db_location_accepts_local_path(self, tmp_path):
        from core.shared_store import check_db_location

        check_db_location(str(tmp_path / "shared_state.db"))  # No raise
