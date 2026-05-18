---
phase: 3
title: "Multi-Worker SQLite Shared State Migration"
status: pending
priority: P1
effort: "2 sprints"
dependencies: [0, 1, 2]
revised: 2026-05-18
revisions:
  - "+1 sprint: per-table durability policy (H1-conc/CC4), atomic rate-limit SQL (H3-conc), ORDER BY tiebreaker (H4-conc), session retention/cleanup (H5-conc), ConversationManager pure-SQLite drop in-memory (H6-conc), document /models/change 35-65s SLA (H2-conc), WAL checkpoint policy (P1-conc), AV exclusion docs (P4-conc), network share check (P5-conc), migration as separate entrypoint (O2-conc), rollback path (O1-conc), schema version mismatch handling (O3-conc), multiprocessing spawn mocking (T1-conc)"
---

# Phase 03: Multi-Worker SQLite Shared State Migration

## Overview

User chốt multi-worker → singleton-per-worker hiện tại broken. Migrate sang SQLite (offline-first, không thêm dependency) với WAL mode cho concurrent reads. Researcher đã identify 8 pitfalls codebase-specific (P1-P8).

**Red-team revisions (2026-05-18):** Plan correct in direction but had 6 critical gaps + 5 performance + 4 operational + 5 test gaps. Production-grade addition adds 1 sprint for per-table durability, atomic SQL primitives, retention/cleanup, rollback, and Windows-specific operational issues.

**TDD-first:** Schema + concurrency tests trước khi migrate logic.

## Requirements

### Functional
- ConversationManager backed by **pure SQLite (NO in-memory dict)**, ordered by `(timestamp, id)` tiebreaker (researcher P3, P8 + H4-conc + H6-conc)
- Analytics qua SQLite, batched insert every 1s (researcher P1, reduced from 5s per P3-conc trade-off)
- Rate limits qua SQLite using **atomic UPDATE...WHERE last_call<? + rowcount==1 pattern** (researcher P2 + H3-conc)
- AppState `current_llm_path` qua `model_state` table; cache 5s TTL (researcher P7 — chỉ share metadata)
- **NEW: Per-worker `model_ready_at` field** so `/models/change` clients distinguish metadata-visible vs serving-ready (closes H2-conc)
- Model performance metrics qua SQLite (researcher P4)
- AppConfig atomic via `INSERT OR REPLACE` (researcher P5)
- PromptManager atomic swap (build dict → swap reference under RLock)
- Reload signals via `reload_signals` table cho cross-worker propagation
- Migration script idempotent (PRAGMA user_version) **and runs as separate entrypoint, NOT per-worker** (closes O2-conc)
- **NEW: Session retention TDD cycle** — designated cleanup worker (env `WORKER_INDEX=0`) deletes expired sessions (closes H5-conc)
- **NEW: Schema version mismatch policy** — db_version > app_max_version → service refuses start (closes O3-conc)
- **NEW: Rollback compatibility** — Phase 03 reads BOTH SQLite + JSON during transition (1 sprint window) so Phase 02 binary can roll back; only writes to SQLite (closes O1-conc)

### Non-functional
- Schema versioning: PRAGMA user_version = 1
- WAL mode: `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000`
- **Per-table durability** (closes H1-conc/CC4):
  - `conversation_messages`, `conversation_sessions`, `app_config`, `model_state` → connection with `synchronous=FULL` (user-facing source of truth, no loss tolerated)
  - `analytics_events`, `model_metrics`, `rate_limits`, `reload_signals` → connection with `synchronous=NORMAL` (telemetry, replayable)
- `wal_autocheckpoint=2000` pages; designated worker runs `PRAGMA wal_checkpoint(TRUNCATE)` every 60s low-traffic (closes P1-conc)
- 4 workers: 100 concurrent /ask requests load test pass — **explicit p95 latency target ≤ 2s, error rate ≤ 1%** (closes P2-conc)
- Cross-worker `/models/change` propagation **metadata < 10s, model-serving 35-65s — documented SLA** (closes H2-conc)
- Existing 512 tests pass (with shared store backend swapped in)
- RAGCache semantic tier (numpy embeddings) stays in-process per researcher P6 (cannot serialize) — **NEW: log measured cache_hit_rate before/after migration** (closes C6 from infra review)
- `data/shared_state.db*` MUST be on local NTFS, not network share (startup check, closes P5-conc)
- AV exclusion documented in `docs/INSTALLATION.md` (closes P4-conc)

## Architecture

```
data/shared_state.db  (SQLite WAL)
├── app_config(key, value, updated_at)                    [synchronous=FULL]
├── conversation_sessions(session_id, created_at,         [synchronous=FULL]
│                          last_active, metadata)
├── conversation_messages(id INTEGER PRIMARY KEY,         [synchronous=FULL]
│                          session_id, role, content,
│                          timestamp REAL, seq INTEGER)
├── analytics_events(id, timestamp, question_hash,        [synchronous=NORMAL]
│                    kb, response_time, ...)
├── rate_limits(key, last_call, count)                    [synchronous=NORMAL]
├── model_metrics(id, model_id, metric_type,              [synchronous=NORMAL]
│                 value, timestamp, context)
├── model_state(key, value, updated_at,                   [synchronous=FULL]
│               model_ready_at_per_worker)
└── reload_signals(component, signal_at, payload)         [synchronous=NORMAL]

PRAGMA user_version=1
PRAGMA journal_mode=WAL
PRAGMA busy_timeout=5000
PRAGMA wal_autocheckpoint=2000

Indexes:
  conversation_sessions(last_active)         -- retention scan
  conversation_messages(session_id, seq)     -- ordered fetch
  analytics_events(timestamp)                -- range queries
  rate_limits(key)                           -- exact lookup
```

Per-worker connection pattern:
- Two `sqlite3.connect(db_path, check_same_thread=False)` connections at startup:
  - `_conn_durable` with `synchronous=FULL`
  - `_conn_telemetry` with `synchronous=NORMAL`
- Writes wrap `BEGIN IMMEDIATE`
- No connection pool library (overhead for this use case)

Cleanup worker:
- Designated by `WORKER_INDEX=0` env (uvicorn/gunicorn passes this; default 0 = cleanup)
- Background thread: every 5 min, `DELETE FROM conversation_sessions WHERE last_active < ? AND session_id NOT IN (active_session_ids)`
- Other workers skip cleanup (avoid contention)

`/models/change` flow (closes H2-conc):
```
T0:  Worker A receives POST /models/change → write model_state.value, signal_at=T0
T0+: All workers' 5s TTL caches expire → reload from DB
T+5: Workers see new path
T+5..T+65: Each worker drains in-flight, calls llama_cpp load (30-60s), sets model_ready_at
T+65: All workers ready
GET /models returns: { current: "/path/B.gguf", workers_ready: 4/4, last_change: T0 }
Client polls until workers_ready == total OR timeout 90s.
```

## Related Code Files

### Create
- `core/shared_store.py` — SQLite wrapper, schema migrations, dual connection (durable + telemetry) per worker
- `core/shared_store_schema.sql` — DDL (CREATE IF NOT EXISTS)
- `scripts/migrate_to_shared_store.py` — one-shot migration: `app_config.json` + `model_performance.json` + conversation pickle (if any) → SQLite. **Standalone entrypoint, NOT called from app** (O2-conc)
- `scripts/check_db_location.py` — startup helper: validate `data/shared_state.db` is on local NTFS (closes P5-conc)
- `core/conversation_cleanup.py` — background thread for designated cleanup worker (closes H5-conc)

### Test files (TDD — write FIRST)
- `tests/test_shared_store_schema.py` — DDL idempotent, PRAGMAs set per-connection
- `tests/test_shared_store_durability_per_table.py` — **NEW (H1-conc/CC4):** verify durable connection has synchronous=FULL, telemetry has NORMAL
- `tests/test_shared_store_concurrent.py` — 4 multiprocessing.Process workers, shared reads/writes (Windows-spawn mock-friendly per T1-conc)
- `tests/test_shared_store_busy_timeout.py` — high-contention writer doesn't block forever
- `tests/test_conversation_memory_sqlite.py` — session created on worker A visible on worker B (pure-SQLite, no in-memory)
- `tests/test_conversation_memory_no_in_memory_dict.py` — **NEW (H6-conc):** ConversationManager has NO `self.sessions` dict; every read hits SQLite
- `tests/test_conversation_ordering_concurrent.py` — **NEW (H4-conc):** 2 workers same session_id same microsecond → ORDER BY (timestamp, id) gives deterministic order
- `tests/test_conversation_session_retention.py` — **NEW (H5-conc):** cleanup worker deletes >30min idle sessions; non-cleanup workers skip
- `tests/test_analytics_cross_worker.py` — events from 4 workers consolidated in /api/analytics/overview
- `tests/test_analytics_buffer_flush_on_shutdown.py` — **NEW (P3-conc):** SIGTERM during 1s buffer window → events flushed
- `tests/test_rate_limit_atomic_sql.py` — **REVISED (H3-conc):** 4 simultaneous /api/v1/cache/clear → exactly 1 succeeds via UPDATE rowcount==1 pattern
- `tests/test_app_config_atomic_writes.py` — concurrent settings updates don't corrupt
- `tests/test_model_state_propagation.py` — /models/change on worker 1 propagates to worker 3 within 10s metadata-wise; **NEW: model_ready_at field tracks per-worker serving readiness** (H2-conc)
- `tests/test_models_change_serving_sla.py` — **NEW (H2-conc):** end-to-end /models/change → first /ask hits new model = up to 65s, documented SLA
- `tests/test_prompt_manager_atomic_reload.py` — concurrent reload doesn't yield empty templates
- `tests/test_migration_script_idempotent.py` — running twice = no-op
- `tests/test_migration_script_partial_failure.py` — **NEW (T5-conc):** disk full / permission denied / corrupted JSON / mid-crash recovery
- `tests/test_migration_runs_as_entrypoint.py` — **NEW (O2-conc):** assert app refuses to start if migration not run
- `tests/test_db_version_mismatch_refuses_start.py` — **NEW (O3-conc):** db_version > app_max_version → refuse start
- `tests/test_db_location_local_disk.py` — **NEW (P5-conc):** UNC path → refuse start with clear error
- `tests/test_pipeline_executor_chunk_copy.py` — concurrent rerank doesn't corrupt shared chunks (in-worker race fix)
- `tests/test_rag_logger_keyed_instances.py` — multiple RAGLogger instances don't clear each other's handlers
- `tests/test_rag_debugger_session_uniqueness.py` — 100 concurrent start_session calls → 100 unique IDs
- `tests/test_rollback_dual_read_compat.py` — **NEW (O1-conc):** Phase 02 binary booting against Phase 03 SQLite reads JSON fallback if SQLite empty

### Modify
- `core/conversation_memory.py` — **drop self.sessions dict entirely; back ConversationManager với conversation_sessions/_messages tables** (closes H6-conc/C5)
- `routes/analytics.py` — replace `_analytics_store` list với SQLite buffered insert (1s flush)
- `routes/api_v1.py` — rate_limit dùng `rate_limits` table với **atomic UPDATE pattern**
- `core/app_config.py` — `INSERT OR REPLACE` pattern, atomic
- `core/model_performance_tracker.py` — INSERT to `model_metrics`, aggregate via SQL
- `routes/state.py` — AppState reads `model_state` table với 5s TTL cache **+ exposes `model_ready_at_per_worker` for /models endpoint** (H2-conc)
- `routes/models.py` — `/models/change` writes signal; `/models` GET reports `workers_ready` count for client polling
- `core/prompt_manager.py` — atomic swap pattern + reload_signals
- `core/cache.py` — keep in-process LRU per worker (P6); **log cache_hit_rate metric for Phase 03 baseline + post-migration measurement**
- `core/pipeline_executor.py:407-444` — copy chunk dicts trước khi mutate rerank scores (in-worker race fix)
- `core/rag_logger.py` — keyed instance dict, lazy module-level instantiation
- `core/rag_debugger.py:239` — append `uuid.uuid4().hex[:8]` to session_id
- `core/app_factory.py` — startup checks: validate db location (local disk), validate db version, validate migration completed; spawn cleanup thread if `WORKER_INDEX=0`

### Documents
- `docs/INSTALLATION.md` — section "Multi-Worker Deployment":
  - First-time migration: `python scripts/migrate_to_shared_store.py`
  - AV exclusion: `Add-MpPreference -ExclusionPath "C:\path\to\data\*.db*"`
  - Network share warning: `data/shared_state.db` MUST be on local NTFS
  - WORKER_INDEX env: only WORKER_INDEX=0 runs cleanup
- `docs/CHANGELOG.md` — `/models/change` SLA = up to 65s; cache_hit_rate baseline + measured delta
- `docs/UPGRADE_RECOMMENDATIONS.md` — rollback path: `mv data/shared_state.db data/shared_state.db.bak; mv data/app_config.json.bak data/app_config.json`

## Implementation Steps (TDD-first)

### Sprint 1 — Foundation + simpler components

#### TDD Cycle 1: Shared store foundation with per-table durability
**Test** (`tests/test_shared_store_schema.py` + `tests/test_shared_store_durability_per_table.py`):
```python
class TestSharedStoreSchema:
    def test_pragmas_set_correctly(self, tmp_db_path):
        from core.shared_store import open_durable_connection, open_telemetry_connection
        conn = open_durable_connection(tmp_db_path)
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
        assert conn.execute("PRAGMA user_version").fetchone()[0] >= 1

    def test_durable_connection_synchronous_full(self, tmp_db_path):
        from core.shared_store import open_durable_connection
        conn = open_durable_connection(tmp_db_path)
        # synchronous: 0=OFF, 1=NORMAL, 2=FULL
        assert conn.execute("PRAGMA synchronous").fetchone()[0] == 2

    def test_telemetry_connection_synchronous_normal(self, tmp_db_path):
        from core.shared_store import open_telemetry_connection
        conn = open_telemetry_connection(tmp_db_path)
        assert conn.execute("PRAGMA synchronous").fetchone()[0] == 1

    def test_schema_idempotent(self, tmp_db_path):
        from core.shared_store import init_schema
        init_schema(tmp_db_path)
        init_schema(tmp_db_path)  # No error

    def test_all_indexes_created(self, tmp_db_path):
        from core.shared_store import init_schema, open_durable_connection
        init_schema(tmp_db_path)
        conn = open_durable_connection(tmp_db_path)
        indexes = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
        expected = {"idx_sessions_last_active", "idx_messages_session_seq", "idx_analytics_timestamp", "idx_rate_limits_key"}
        assert expected.issubset(indexes)

    def test_db_location_check_rejects_unc(self, tmp_path, monkeypatch):
        from core.shared_store import check_db_location
        with pytest.raises(RuntimeError, match="UNC|network|local disk"):
            check_db_location(r"\\server\share\db.sqlite")

    def test_db_version_mismatch_refuses_open(self, tmp_db_path):
        from core.shared_store import init_schema, open_durable_connection
        init_schema(tmp_db_path)
        conn = open_durable_connection(tmp_db_path)
        conn.execute("PRAGMA user_version = 99")
        conn.commit()
        conn.close()
        from core.shared_store import open_durable_connection
        with pytest.raises(RuntimeError, match="version"):
            open_durable_connection(tmp_db_path, app_max_version=1)
```

#### TDD Cycle 2: Concurrent access (REVISED with mock for Windows spawn)
**Test** (`tests/test_shared_store_concurrent.py`):
```python
@pytest.mark.multiprocess
class TestSharedStoreConcurrency:
    def test_four_workers_can_read_concurrently(self, tmp_db_path):
        """Use multiprocessing.Process with mock_app entrypoint (no model loads on Windows spawn)."""
        from multiprocessing import Process, Queue
        from core.shared_store import init_schema
        init_schema(tmp_db_path)
        # Seed
        from core.shared_store import open_durable_connection
        conn = open_durable_connection(tmp_db_path)
        conn.execute("INSERT INTO app_config(key, value) VALUES (?, ?)", ("test", "value"))
        conn.commit()
        conn.close()

        results = Queue()
        def reader_worker(db_path, q):
            # IMPORTANT: do NOT import core.app_factory here — Windows spawn would re-init models
            import sqlite3
            c = sqlite3.connect(str(db_path))
            row = c.execute("SELECT value FROM app_config WHERE key='test'").fetchone()
            q.put(row[0] if row else None)

        procs = [Process(target=reader_worker, args=(str(tmp_db_path), results)) for _ in range(4)]
        for p in procs: p.start()
        for p in procs: p.join(timeout=5)
        assert all(p.exitcode == 0 for p in procs)
        all_results = [results.get() for _ in range(4)]
        assert all(r == "value" for r in all_results)
```

**Note (T1-conc fix):** Concurrency tests must use lightweight reader workers that import only `sqlite3`, not the full app. CI runners (4-8GB) cannot afford 4× model load via Windows spawn.

#### TDD Cycle 3: Conversation memory pure SQLite (REVISED H6-conc)
**Test** (`tests/test_conversation_memory_no_in_memory_dict.py`):
```python
class TestConversationMemoryPureSQLite:
    def test_no_self_sessions_dict(self, tmp_db_path, monkeypatch):
        from core.conversation_memory import ConversationManager
        cm = ConversationManager(db_path=tmp_db_path)
        # Implementation must not have a sessions dict cache
        assert not hasattr(cm, "sessions") or cm.sessions == {}
        # Or assert __dict__ contains no DefaultDict / dict caching exchanges

    def test_session_visible_across_instances(self, tmp_db_path):
        """Two ConversationManager instances on same DB see same data."""
        from core.conversation_memory import ConversationManager
        cm1 = ConversationManager(db_path=tmp_db_path)
        sid = cm1.create_session()
        cm1.add_exchange(sid, "q1", "a1")

        cm2 = ConversationManager(db_path=tmp_db_path)
        history = cm2.get_history(sid)
        assert len(history) == 1 and history[0].question == "q1"
```

**Test** (`tests/test_conversation_ordering_concurrent.py`):
```python
class TestConversationOrderingConcurrent:
    def test_same_microsecond_ordered_by_id(self, tmp_db_path):
        """Windows time.time() resolution = 15.6ms; concurrent inserts may share timestamp."""
        from core.conversation_memory import ConversationManager
        from concurrent.futures import ThreadPoolExecutor
        cm = ConversationManager(db_path=tmp_db_path)
        sid = cm.create_session()
        # Force same timestamp by patching time.time
        import time
        original_time = time.time()

        def add_user(idx):
            cm.add_exchange(sid, f"user{idx}", f"assist{idx}")

        with ThreadPoolExecutor(max_workers=4) as ex:
            list(ex.map(add_user, range(20)))

        history = cm.get_history(sid, limit=20)
        # Strictly monotonic by (timestamp, id) — ID monotonic within same timestamp
        for i in range(len(history) - 1):
            assert (history[i].timestamp, history[i].id) <= (history[i+1].timestamp, history[i+1].id)

    def test_role_alternation_preserved(self, tmp_db_path):
        from core.conversation_memory import ConversationManager
        cm = ConversationManager(db_path=tmp_db_path)
        sid = cm.create_session()
        for i in range(5):
            cm.add_exchange(sid, f"q{i}", f"a{i}")
        history = cm.get_history(sid)
        roles = [m.role for m in history]
        # Even index = user, odd = assistant
        for i, role in enumerate(roles):
            expected = "user" if i % 2 == 0 else "assistant"
            assert role == expected
```

#### TDD Cycle 4: Rate limit atomic SQL (REVISED H3-conc)
**Test** (`tests/test_rate_limit_atomic_sql.py`):
```python
class TestRateLimitAtomic:
    def test_single_writer_wins_via_rowcount(self, tmp_db_path):
        """4 concurrent UPDATE...WHERE last_call < (now-window) → exactly 1 has rowcount==1."""
        from core.shared_store import init_schema, open_telemetry_connection
        init_schema(tmp_db_path)
        # Seed: last_call = 0 (stale)
        conn = open_telemetry_connection(tmp_db_path)
        conn.execute("INSERT INTO rate_limits(key, last_call) VALUES (?, ?)", ("cache_clear", 0))
        conn.commit()
        conn.close()

        results = []
        def attempt(idx):
            from core.rate_limit import try_acquire_rate_limit
            now = time.time()
            granted = try_acquire_rate_limit(tmp_db_path, "cache_clear", now=now, window=60)
            results.append(granted)

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=4) as ex:
            list(ex.map(attempt, range(4)))

        # Exactly 1 grant
        assert sum(results) == 1, f"Expected 1 grant, got {sum(results)}: {results}"
```

**Implementation** (`core/rate_limit.py`):
```python
def try_acquire_rate_limit(db_path, key: str, now: float, window: float) -> bool:
    """Atomic: returns True if this caller acquires the slot, False otherwise."""
    conn = open_telemetry_connection(db_path)
    try:
        cur = conn.execute(
            "UPDATE rate_limits SET last_call=? WHERE key=? AND last_call<?",
            (now, key, now - window)
        )
        conn.commit()
        return cur.rowcount == 1
    finally:
        conn.close()
```

#### TDD Cycle 5: Analytics SQLite + buffer flush on shutdown
(As original + new shutdown flush test for P3-conc)

#### TDD Cycle 6: AppConfig atomic writes
(As original)

#### TDD Cycle 7: Prompt manager atomic swap + reload_signals
(As original)

#### TDD Cycle 8: In-worker race fixes
(As original — chunk copy, logger keying, debugger session uuid)

#### TDD Cycle 9: Conversation session retention (NEW H5-conc)
**Test** (`tests/test_conversation_session_retention.py`):
```python
class TestSessionRetention:
    def test_cleanup_worker_deletes_expired(self, tmp_db_path, monkeypatch):
        monkeypatch.setenv("WORKER_INDEX", "0")
        from core.conversation_memory import ConversationManager
        from core.conversation_cleanup import run_cleanup_pass

        cm = ConversationManager(db_path=tmp_db_path)
        sid_old = cm.create_session()
        cm.add_exchange(sid_old, "q", "a")
        # Backdate
        from core.shared_store import open_durable_connection
        conn = open_durable_connection(tmp_db_path)
        conn.execute("UPDATE conversation_sessions SET last_active=? WHERE session_id=?", (0, sid_old))
        conn.commit()

        sid_new = cm.create_session()
        cm.add_exchange(sid_new, "q", "a")

        run_cleanup_pass(tmp_db_path, max_idle_seconds=1800)
        all_sessions = [r[0] for r in conn.execute("SELECT session_id FROM conversation_sessions")]
        assert sid_old not in all_sessions
        assert sid_new in all_sessions

    def test_non_cleanup_worker_skips(self, tmp_db_path, monkeypatch):
        monkeypatch.setenv("WORKER_INDEX", "1")  # Not the cleanup worker
        from core.conversation_cleanup import should_run_cleanup
        assert should_run_cleanup() is False

    def test_cleanup_deletes_orphan_messages(self, tmp_db_path):
        """ON DELETE CASCADE OR explicit delete of messages when session deleted."""
        from core.shared_store import open_durable_connection
        conn = open_durable_connection(tmp_db_path)
        # ... after cleanup, no messages with deleted session_id
```

### Sprint 2 — AppState + model state propagation + migration

#### TDD Cycle 10: model_state propagation with serving readiness (REVISED H2-conc)
**Test** (`tests/test_model_state_propagation.py` + `tests/test_models_change_serving_sla.py`):
```python
class TestModelStatePropagationMetadata:
    @pytest.mark.multiprocess
    def test_metadata_visible_within_10s(self, tmp_db_path):
        """Worker A writes; worker B sees within 10s (5s TTL + 5s margin)."""
        ...

class TestModelsChangeServingSLA:
    def test_workers_ready_field_in_models_response(self, auth_client, tmp_db_path):
        """GET /models returns {workers_ready: N/M, last_change: timestamp}."""
        response = auth_client.get("/models")
        body = response.json()
        assert "workers_ready" in body
        assert "/" in str(body["workers_ready"])  # "4/4" format

    @pytest.mark.slow
    def test_change_to_first_serving_within_documented_sla(self, auth_client, monkeypatch):
        """Documented SLA: up to 65s for all workers to load new model."""
        # Skip if real model loading not feasible in test env
        # Use mock that simulates 3s "load" delay per worker
        ...
```

#### TDD Cycle 11: Migration script (REVISED with partial-failure tests)
**Test** (`tests/test_migration_script_idempotent.py` + `tests/test_migration_script_partial_failure.py`):
```python
class TestMigration:
    def test_run_twice_no_op(self, tmp_path):
        # As before
        ...

    def test_archives_originals_with_timestamp(self, tmp_path):
        # As before — but archive name includes timestamp for retention policy
        ...

    def test_disk_full_aborts_cleanly(self, tmp_path, monkeypatch):
        """Mock os.fsync to raise OSError → migration rolls back."""
        ...

    def test_corrupted_json_input_aborts(self, tmp_path):
        (tmp_path / "app_config.json").write_text("{malformed")
        from scripts.migrate_to_shared_store import run_migration
        with pytest.raises(ValueError, match="JSON|corrupted"):
            run_migration(tmp_path)
        # No partial state in DB
        assert not (tmp_path / "shared_state.db").exists() or _db_empty(tmp_path / "shared_state.db")

    def test_mid_migration_crash_resumable(self, tmp_path):
        """Simulate crash after first table written; resume on next run."""
        ...

class TestMigrationEntrypoint:
    def test_app_refuses_start_if_migration_not_run(self, tmp_path, monkeypatch):
        """If app_config.json exists AND app_config table empty → service refuses start."""
        (tmp_path / "data").mkdir()
        (tmp_path / "data" / "app_config.json").write_text('{"foo": "bar"}')
        # No SQLite migration run
        monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
        from core.app_factory import create_app
        with pytest.raises(RuntimeError, match="migration|migrate_to_shared_store"):
            create_app(test_mode=True)
```

#### TDD Cycle 12: Rollback compatibility (NEW O1-conc)
**Test** (`tests/test_rollback_dual_read_compat.py`):
```python
class TestRollbackCompat:
    def test_phase02_can_read_archived_json(self, tmp_path):
        """After Phase 03 migrates and archives, reverting to Phase 02 binary should work via .bak rename."""
        # Setup: simulate Phase 03 archived state
        (tmp_path / "data" / "app_config.json.bak").write_text('{"foo": "bar"}')
        # Phase 02 doesn't know about SQLite — looks for .json
        # Operator's rollback procedure:
        import shutil
        shutil.move(tmp_path / "data" / "app_config.json.bak", tmp_path / "data" / "app_config.json")
        # Now Phase 02 binary reads .json normally
        # (We can't test against Phase 02 binary; just assert rename works and json is valid)
        import json
        assert json.loads((tmp_path / "data" / "app_config.json").read_text()) == {"foo": "bar"}

    def test_archive_retention_30_days(self, tmp_path):
        """Cleanup script deletes .bak older than 30 days. Newer kept."""
        ...
```

#### TDD Cycle 13: Model performance tracker SQLite
(As original)

#### Load test (Phase 03 success criteria)
Run manually pre-merge:
```bash
# Setup
python scripts/migrate_to_shared_store.py
uvicorn index_and_run:app --workers 4 &
# Generate load
python scripts/load_test_concurrent_ask.py --requests 100 --concurrency 50
# Assert
# - p95 latency ≤ 2s
# - error rate ≤ 1%
# - analytics shows ≥99 events
# - no SQLITE_BUSY storms in logs
```

## Todo List

### Sprint 1
- [ ] TDD Cycle 1: shared_store schema + per-table durability connections
- [ ] TDD Cycle 2: Concurrent access (4 lightweight reader processes — no model load)
- [ ] TDD Cycle 3: Conversation memory pure-SQLite (drop in-memory dict)
- [ ] TDD Cycle 4: Rate limit atomic UPDATE rowcount==1 pattern
- [ ] TDD Cycle 5: Analytics SQLite + 1s buffer + shutdown flush
- [ ] TDD Cycle 6: AppConfig atomic writes
- [ ] TDD Cycle 7: Prompt manager atomic swap
- [ ] TDD Cycle 8: In-worker race fixes (chunk copy, logger keying, debugger session uuid)
- [ ] TDD Cycle 9: Conversation session retention (cleanup worker)

### Sprint 2
- [ ] TDD Cycle 10: model_state propagation + workers_ready serving SLA
- [ ] TDD Cycle 11: Migration script (idempotent + partial-failure modes + entrypoint enforcement)
- [ ] TDD Cycle 12: Rollback dual-read compatibility
- [ ] TDD Cycle 13: Model performance tracker SQLite
- [ ] Load test: 4 workers, 100 concurrent /ask, p95 ≤ 2s, error ≤ 1%
- [ ] Document AV exclusions, network share warning, WORKER_INDEX env in docs/INSTALLATION.md
- [ ] cache_hit_rate measurement: log baseline (pre-Phase-03), measure delta post-migration

## Success Criteria

- [ ] All Phase 03 test files PASS
- [ ] `pytest tests/ -v -m multiprocess` PASS
- [ ] `pytest tests/ -v` (full suite) PASS
- [ ] Manual: `uvicorn ... --workers 4` then 100 concurrent /ask → analytics endpoint shows ≥99 events; **p95 ≤ 2s; error rate ≤ 1%**
- [ ] Manual: `/models/change` on worker 1 → metadata propagates to worker 3 within 10s; serving-ready within documented 65s SLA
- [ ] Manual: 4 simultaneous `/api/v1/cache/clear` → exactly 1 succeeds (3 rejected)
- [ ] No `dictionary changed size during iteration` errors under load
- [ ] Migration script idempotent (run twice = no-op); partial-failure tests pass
- [ ] App refuses to start if migration not run AND legacy JSON files present
- [ ] App refuses to start if `data/shared_state.db` on UNC/network path
- [ ] App refuses to start if db_version > app_max_version (forward-incompatible)
- [ ] `.gitignore` excludes `data/shared_state.db*`
- [ ] cache_hit_rate measured: documented in CHANGELOG (acceptable threshold ≥30% per researcher P6)
- [ ] **`docs/INSTALLATION.md`** has AV exclusion + WORKER_INDEX + migration steps
- [ ] **Rollback procedure documented** in `docs/UPGRADE_RECOMMENDATIONS.md`
- [ ] ConversationManager has NO `self.sessions` in-memory dict (drift check)
- [ ] Conversation history `ORDER BY timestamp, id` confirmed in SQL (not just timestamp)

## Risk Assessment

- **Risk:** SQLite write contention → 5s busy_timeout exceeded → 500s
  - **Mitigation:** Batch analytics insert every 1s; WAL handles 1 writer + N readers efficiently; concurrent test catches regression. Two-DB-file split (analytics.db separate) as fallback if measured contention >5%.
- **Risk:** Migration script corrupts existing data
  - **Mitigation:** Run on copy first; archive originals to `data/archive_YYYYMMDD/`; test_migration_script_idempotent + partial_failure catches.
- **Risk:** AppState 5s TTL cache means /models/change has 5s metadata propagation delay + 30-60s model load
  - **Mitigation:** Document SLA explicitly (up to 65s). Expose `workers_ready` field for client polling. Test enforces SLA gates.
- **Risk:** RAGCache per-worker → cache hit rate drops by N (researcher P6 — accepted)
  - **Mitigation:** Document trade-off; measure cache_hit_rate before+after; if drops below 30%, escalate (revisit shared cache approach in follow-up phase).
- **Risk:** Windows file locking with WAL on local NTFS — researcher concern about mapped network drives
  - **Mitigation:** Startup check (`check_db_location.py`) refuses non-local paths. AV exclusion documented.
- **Risk (NEW):** synchronous=FULL on durable connection slows conversation INSERT
  - **Mitigation:** Conversation writes are 1-2 INSERTs per /ask; expected <5ms latency penalty per researcher SQLite benchmarks. Acceptable given user-facing data integrity requirement.
- **Risk (NEW):** Cleanup thread on WORKER_INDEX=0 misses if uvicorn doesn't pass index env
  - **Mitigation:** Default `WORKER_INDEX=0` if unset. Document required env in INSTALLATION.md. Worker 0 always runs cleanup; multi-worker just opts others out.
- **Risk (NEW):** Multiprocessing tests on Windows spawn 4× full app → CI OOM
  - **Mitigation:** Test workers use lightweight `import sqlite3` only; never import core.app_factory in subprocess. T1-conc closed.
- **Risk (NEW):** Operator forgets to run migration script before starting service
  - **Mitigation:** Service refuses start if legacy JSON exists AND SQLite empty (TDD Cycle 11). Clear error message with command to run.

## Security Considerations

- `data/shared_state.db` permissions: 0600 (owner only) on Linux; equivalent ACL on Windows (default — single-user typical)
- No raw user query in analytics (use first-50-chars hash via SHA256 truncation)
- Migration script must không commit `.db` to git → verify `.gitignore`
- AV exclusion documented but operators must apply
- Rate limit atomic SQL prevents trivial DoS via concurrent requests

## Next Steps

Sau khi Phase 03 merges và verifies under load:
- Phase 04: Refactor oversized modules (parallel với Phase 05 Sprint 2 by file boundaries)
- Phase 05 Sprint 1 (acceptance tests) ALREADY COMPLETED before Phase 04 Sprint 1 (per CC5 swap — see master plan)
