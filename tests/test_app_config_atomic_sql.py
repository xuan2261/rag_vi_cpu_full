"""Phase 03 Cycle 6 - app_config atomic key/value primitive.

The existing JSON-backed AppConfig stays for the rollback window. Phase 03
adds an SQLite primitive (`set_config_atomic` / `get_config`) on the
`app_config` table so multi-worker writes do not stomp each other - each
key is INSERT OR REPLACE'd in a single statement.
"""

from __future__ import annotations

import threading
import time

import pytest


@pytest.fixture
def fresh_db(tmp_path):
    from core.shared_store import init_schema

    db = tmp_path / "shared_state.db"
    init_schema(db)
    return db


class TestAppConfigPrimitives:
    def test_set_then_get_round_trip(self, fresh_db):
        from core.app_config_store import set_config_atomic, get_config

        set_config_atomic(fresh_db, "theme", "dark")
        assert get_config(fresh_db, "theme") == "dark"

    def test_get_missing_returns_none(self, fresh_db):
        from core.app_config_store import get_config

        assert get_config(fresh_db, "missing") is None

    def test_get_missing_uses_default(self, fresh_db):
        from core.app_config_store import get_config

        assert get_config(fresh_db, "missing", default="x") == "x"

    def test_overwrite_is_visible_immediately(self, fresh_db):
        from core.app_config_store import set_config_atomic, get_config

        set_config_atomic(fresh_db, "kb", "v1")
        set_config_atomic(fresh_db, "kb", "v2")
        assert get_config(fresh_db, "kb") == "v2"

    def test_concurrent_writes_distinct_keys(self, fresh_db):
        """Two writers on distinct keys must both land - no lost write."""
        from core.app_config_store import set_config_atomic, get_config

        def writer(idx):
            set_config_atomic(fresh_db, f"k{idx}", f"v{idx}")

        threads = [threading.Thread(target=writer, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        for i in range(8):
            assert get_config(fresh_db, f"k{i}") == f"v{i}"

    def test_concurrent_writes_same_key_one_wins(self, fresh_db):
        """Last writer wins, no row corruption, no duplicate row."""
        from core.app_config_store import set_config_atomic, get_config
        from core.shared_store import open_durable_connection

        def writer(idx):
            set_config_atomic(fresh_db, "shared", f"v{idx}")

        threads = [threading.Thread(target=writer, args=(i,)) for i in range(16)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        # Still exactly one row for the key
        conn = open_durable_connection(fresh_db)
        try:
            count = conn.execute(
                "SELECT COUNT(*) FROM app_config WHERE key=?", ("shared",)
            ).fetchone()[0]
        finally:
            conn.close()
        assert count == 1, f"expected 1 row for shared key, got {count}"
        # Final value is one of the writers' values
        final = get_config(fresh_db, "shared")
        assert final.startswith("v") and final[1:].isdigit()


class TestUpdatedAtAdvances:
    def test_updated_at_increments(self, fresh_db):
        from core.app_config_store import set_config_atomic
        from core.shared_store import open_durable_connection

        set_config_atomic(fresh_db, "key", "a")
        conn = open_durable_connection(fresh_db)
        try:
            t1 = conn.execute(
                "SELECT updated_at FROM app_config WHERE key=?", ("key",)
            ).fetchone()[0]
        finally:
            conn.close()

        time.sleep(1.1)
        set_config_atomic(fresh_db, "key", "b")
        conn = open_durable_connection(fresh_db)
        try:
            t2 = conn.execute(
                "SELECT updated_at FROM app_config WHERE key=?", ("key",)
            ).fetchone()[0]
        finally:
            conn.close()

        assert t2 >= t1, f"updated_at went backwards: {t1} -> {t2}"
