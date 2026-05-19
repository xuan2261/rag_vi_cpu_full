"""Phase 03 Cycle 2 - concurrent access to shared_state.db.

Spawned reader workers must NOT import core.app_factory (Windows spawn
would re-init models and OOM CI). Lightweight readers use only `sqlite3`.
"""

from __future__ import annotations

import multiprocessing as mp
import sqlite3
import threading
import time
from pathlib import Path

import pytest


def _light_reader(db_path: str, key: str, q):
    """Subprocess entrypoint. Imports only sqlite3 - no app code."""
    import sqlite3 as _sql

    conn = _sql.connect(db_path, timeout=5)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        row = conn.execute(
            "SELECT value FROM app_config WHERE key=?", (key,)
        ).fetchone()
        q.put(row[0] if row else None)
    finally:
        conn.close()


def _light_writer(db_path: str, key: str, value: str, q):
    import sqlite3 as _sql

    conn = _sql.connect(db_path, timeout=5)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute(
            "INSERT OR REPLACE INTO app_config(key, value, updated_at) "
            "VALUES (?, ?, strftime('%s','now'))",
            (key, value),
        )
        conn.commit()
        q.put("ok")
    finally:
        conn.close()


@pytest.mark.multiprocess
class TestSharedStoreConcurrentReads:
    def test_four_workers_can_read_concurrently(self, tmp_path):
        from core.shared_store import init_schema, open_durable_connection

        db = tmp_path / "shared_state.db"
        init_schema(db)
        seed = open_durable_connection(db)
        try:
            seed.execute(
                "INSERT INTO app_config(key, value) VALUES (?, ?)",
                ("greet", "hello"),
            )
            seed.commit()
        finally:
            seed.close()

        ctx = mp.get_context("spawn")
        results = ctx.Queue()
        procs = [
            ctx.Process(target=_light_reader, args=(str(db), "greet", results))
            for _ in range(4)
        ]
        for p in procs:
            p.start()
        for p in procs:
            p.join(timeout=15)
        for p in procs:
            assert p.exitcode == 0, f"reader exited {p.exitcode}"

        collected = [results.get(timeout=5) for _ in range(4)]
        assert collected == ["hello"] * 4


class TestSharedStoreConcurrentWrites:
    """Threaded writer contention - WAL must not deadlock."""

    def test_threads_writing_distinct_keys_do_not_block(self, tmp_path):
        from core.shared_store import init_schema, open_durable_connection

        db = tmp_path / "shared_state.db"
        init_schema(db)

        results = []
        errors = []

        def writer(idx):
            try:
                conn = open_durable_connection(db)
                conn.execute(
                    "INSERT OR REPLACE INTO app_config(key, value) VALUES (?, ?)",
                    (f"key_{idx}", f"val_{idx}"),
                )
                conn.commit()
                conn.close()
                results.append(idx)
            except Exception as e:
                errors.append((idx, e))

        threads = [threading.Thread(target=writer, args=(i,)) for i in range(8)]
        start = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)
        elapsed = time.perf_counter() - start

        assert not errors, f"writers raised: {errors}"
        assert sorted(results) == list(range(8))
        # 8 small writes against WAL should clear in well under busy_timeout
        assert elapsed < 5.0, f"writes took {elapsed:.2f}s - WAL contention?"

    def test_busy_timeout_set_on_durable_conn(self, tmp_path):
        from core.shared_store import init_schema, open_durable_connection

        db = tmp_path / "shared_state.db"
        init_schema(db)
        conn = open_durable_connection(db)
        try:
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
        finally:
            conn.close()
