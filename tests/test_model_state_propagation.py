"""Phase 03 Cycle 10 — model_state cross-worker propagation (H2-conc).

Contract:
  1. ``set_current_model(db_path, kind, path, *, signal_at)`` writes a row
     into ``model_state`` so other workers see the change.
  2. ``get_current_model(db_path, kind, *, ttl=5.0)`` returns the latest
     value, with a 5-second in-process cache (avoid hammering SQLite on
     every /ask).
  3. ``mark_worker_ready(db_path, kind, worker_index, ready_at)`` updates
     the per-worker readiness JSON in ``model_state.model_ready_at_per_worker``.
  4. ``workers_ready_count(db_path, kind, total_workers)`` returns
     "<ready>/<total>" string for the /models endpoint.
"""

from __future__ import annotations

import json
import time

import pytest


@pytest.fixture
def fresh_db(tmp_path):
    from core.shared_store import init_schema

    db = tmp_path / "shared_state.db"
    init_schema(db)
    return db


class TestSetGetModelState:
    def test_set_and_get_roundtrip(self, fresh_db):
        from core.model_state_store import (
            get_current_model,
            set_current_model,
        )

        set_current_model(str(fresh_db), "llm", "/models/A.gguf", signal_at=time.time())
        v = get_current_model(str(fresh_db), "llm", ttl=0.0)
        assert v["path"] == "/models/A.gguf"
        assert v["signal_at"] > 0

    def test_set_overwrites_existing(self, fresh_db):
        from core.model_state_store import (
            get_current_model,
            set_current_model,
        )

        set_current_model(str(fresh_db), "llm", "/models/A.gguf", signal_at=time.time())
        set_current_model(str(fresh_db), "llm", "/models/B.gguf", signal_at=time.time())
        v = get_current_model(str(fresh_db), "llm", ttl=0.0)
        assert v["path"] == "/models/B.gguf"

    def test_get_unknown_kind_returns_none(self, fresh_db):
        from core.model_state_store import get_current_model

        assert get_current_model(str(fresh_db), "embedder", ttl=0.0) is None


class TestTTLCache:
    def test_cache_hit_within_ttl(self, fresh_db, monkeypatch):
        """Within TTL window, get_current_model must NOT re-read SQLite."""
        from core import model_state_store
        from core.model_state_store import (
            get_current_model,
            set_current_model,
        )

        set_current_model(str(fresh_db), "llm", "/models/A.gguf", signal_at=time.time())
        get_current_model(str(fresh_db), "llm", ttl=5.0)  # warm cache

        calls = {"n": 0}
        original = model_state_store._read_state_row

        def spy(*args, **kwargs):
            calls["n"] += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(model_state_store, "_read_state_row", spy)
        for _ in range(5):
            get_current_model(str(fresh_db), "llm", ttl=5.0)
        assert calls["n"] == 0, "TTL cache should suppress SQLite reads"

    def test_cache_expires(self, fresh_db):
        """ttl=0 always re-reads."""
        from core.model_state_store import (
            get_current_model,
            set_current_model,
        )

        set_current_model(str(fresh_db), "llm", "/models/A.gguf", signal_at=time.time())
        get_current_model(str(fresh_db), "llm", ttl=5.0)
        # Mutate via SQLite without going through the cache-aware setter
        from core.shared_store import open_durable_connection
        conn = open_durable_connection(fresh_db)
        try:
            conn.execute(
                "UPDATE model_state SET value=? WHERE key=?",
                (json.dumps({"path": "/models/C.gguf", "signal_at": time.time()}), "llm"),
            )
            conn.commit()
        finally:
            conn.close()

        # ttl=0 forces re-read
        v = get_current_model(str(fresh_db), "llm", ttl=0.0)
        assert v["path"] == "/models/C.gguf"


class TestPerWorkerReadiness:
    def test_mark_worker_ready_sets_field(self, fresh_db):
        from core.model_state_store import (
            mark_worker_ready,
            set_current_model,
            get_worker_readiness,
        )

        set_current_model(str(fresh_db), "llm", "/models/A.gguf", signal_at=time.time())
        mark_worker_ready(str(fresh_db), "llm", worker_index=0, ready_at=time.time())
        readiness = get_worker_readiness(str(fresh_db), "llm")
        assert "0" in readiness
        assert isinstance(readiness["0"], float)

    def test_multiple_workers_recorded(self, fresh_db):
        from core.model_state_store import (
            mark_worker_ready,
            set_current_model,
            get_worker_readiness,
        )

        set_current_model(str(fresh_db), "llm", "/models/A.gguf", signal_at=time.time())
        for i in range(4):
            mark_worker_ready(str(fresh_db), "llm", worker_index=i, ready_at=time.time())
        readiness = get_worker_readiness(str(fresh_db), "llm")
        assert {"0", "1", "2", "3"}.issubset(readiness.keys())

    def test_workers_ready_count_format(self, fresh_db):
        from core.model_state_store import (
            mark_worker_ready,
            set_current_model,
            workers_ready_count,
        )

        set_current_model(str(fresh_db), "llm", "/models/A.gguf", signal_at=time.time())
        mark_worker_ready(str(fresh_db), "llm", worker_index=0, ready_at=time.time())
        mark_worker_ready(str(fresh_db), "llm", worker_index=1, ready_at=time.time())
        s = workers_ready_count(str(fresh_db), "llm", total_workers=4)
        assert s == "2/4"

    def test_workers_ready_resets_on_set(self, fresh_db):
        """Calling set_current_model with a new path must clear stale readiness
        — old workers haven't loaded the new model yet."""
        from core.model_state_store import (
            mark_worker_ready,
            set_current_model,
            get_worker_readiness,
        )

        set_current_model(str(fresh_db), "llm", "/models/A.gguf", signal_at=time.time())
        mark_worker_ready(str(fresh_db), "llm", worker_index=0, ready_at=time.time())
        mark_worker_ready(str(fresh_db), "llm", worker_index=1, ready_at=time.time())

        set_current_model(str(fresh_db), "llm", "/models/B.gguf", signal_at=time.time())
        readiness = get_worker_readiness(str(fresh_db), "llm")
        assert readiness == {}, (
            "switching to a new model path must reset per-worker readiness"
        )


class TestCrossInstanceVisibility:
    def test_set_visible_to_independent_reader(self, fresh_db):
        """Writer and reader use separate SQLite connections; reader sees the
        update once cache TTL passes (ttl=0 here)."""
        from core.model_state_store import (
            get_current_model,
            set_current_model,
        )

        set_current_model(str(fresh_db), "llm", "/models/A.gguf", signal_at=time.time())
        v = get_current_model(str(fresh_db), "llm", ttl=0.0)
        assert v["path"] == "/models/A.gguf"
