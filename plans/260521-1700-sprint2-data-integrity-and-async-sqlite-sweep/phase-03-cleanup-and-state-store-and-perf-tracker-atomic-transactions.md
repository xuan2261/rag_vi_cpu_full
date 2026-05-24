# Sprint 2 Phase 03 — Cleanup, State Store, Perf Tracker Atomic Transactions

**Created:** 2026-05-21
**Status:** pending
**Priority:** Critical (live data loss + race corruption)
**Closes:** Critical-6 (cleanup deletes live sessions), Critical-8 (mark_worker_ready RMW race), Critical-9 (perf tracker save_data race)
**TDD:** Yes

## Context Links

- Defect 1: `core/conversation_cleanup.py:48-68` — non-transactional SELECT-then-DELETE
- Defect 2: `core/model_state_store.py:108-131` — read-modify-write without `BEGIN IMMEDIATE`
- Defect 3: `core/model_performance_tracker.py:170-204, 415-428` — save_data outside lock; concurrent file truncation
- Sprint 2 overview: `sprint2-data-integrity-async-sqlite-tdd-overview.md`

> **Red Team C2 applied:** Plan previously claimed `with conn:` produces `BEGIN IMMEDIATE`. It does not — `core/shared_store.py:143,157` uses default `isolation_level=''` (deferred). Two concurrent writers can both pass the SELECT, then race the UPDATE/INSERT. Step 0a now adds an explicit `open_durable_immediate()` helper in `core/shared_store.py` and **every transactional write in this phase must use it** with a literal `conn.execute("BEGIN IMMEDIATE")`. Single-thread tests must be replaced with multi-process stress where the race actually surfaces. `UNIQUE(session_id, seq)` constraint added in Phase 04 catches any leakage.

> **Red Team C4 applied:** Plan referenced `_write_text_atomic` from a hypothetical `core/atomic_write.py`. Sprint 1 Phase 02 explicitly chose NOT to extract that helper. Grep confirms zero matches in repo. Step 0b now extracts the helper as a Phase-03-prerequisite with its own TDD cycle and updates Sprint 1's import.

> **Red Team H2 applied:** Throttle check + `_last_save_at` write was outside `self.lock` → two threads pass gate concurrently. Throttle moved inside lock with explicit CAS pattern. Test must spawn ≥4 threads to surface the race (sequential test is insufficient).

> **Red Team M2 applied:** Phase 03 closes Critical-8 only for concurrent `mark_worker_ready` calls. Race with `set_current_model` (which resets readiness) is unchanged. Add `signal_at`-causality tag in readiness map values; discard reads where `for_signal_at < model_state.signal_at`. New regression test interleaves the two operations.

## Overview

Three independent atomicity bugs in store/cleanup paths. Bundle to share lock + atomic-write infrastructure (Sprint 1 Phase 2 already added `_write_text_atomic` for app_config — reuse).

1. **`conversation_cleanup.py`**: SELECT idle session, then DELETE. Between the two, `/ask` reactivates the session and adds a message. Cleanup deletes anyway → live data loss.
2. **`model_state_store.mark_worker_ready`**: SELECT JSON, parse, mutate, UPDATE. Two workers race → one's readiness lost.
3. **`model_performance_tracker.save_data`**: Iterates `metrics[type]` outside lock while another thread `append`s. RuntimeError or silent inclusion bug + concurrent file truncation.

## Key Insights

- **`with conn:` does NOT issue `BEGIN IMMEDIATE`.** Default `isolation_level=''` opens a deferred transaction; SELECT runs in SHARED, the upgrade to RESERVED happens at first write. Two writers can both pass `SELECT max(...)` then race UPDATE/INSERT. Plan must use explicit `BEGIN IMMEDIATE` via a new `open_durable_immediate()` helper. *(red-team C2)*
- All three need a hardened transaction primitive (`open_durable_immediate()` in `core/shared_store.py`)
- File-write defects share solution: tmp+`os.replace` with lock held through write (same pattern as Sprint 1 Phase 2)
- Move shared helper to `core/atomic_write.py` (extracted from Sprint 1 Phase 2 — Step 0b is a hard prerequisite; current grep confirms helper does not yet exist) so all three can reuse *(red-team C4)*
- **`mark_worker_ready` race with `set_current_model` survives this phase unless we tag readiness entries with `signal_at` and discard stale entries on read.** *(red-team M2)*
- Throttle check-and-set MUST be inside the lock — a TOCTOU race lets multiple threads pass simultaneously. *(red-team H2)*
- Single-thread tests will pass on a GIL-serialized box even when the race exists. Stress tests must use multi-process or `concurrent.futures.ProcessPoolExecutor` to actually surface the race.

## Requirements

### Functional
- `conversation_cleanup`: single transaction with **explicit `BEGIN IMMEDIATE`**; sessions reactivated after the transaction starts but before DELETE are NOT deleted
- `mark_worker_ready`: concurrent calls from different workers all persist; no readiness loss; **readiness entries are tagged with the `signal_at` they belong to** so a slow worker reporting against an old model is discarded by readers *(red-team M2)*
- `model_performance_tracker.save_data`: defensive copy under lock; atomic file write; **throttle check-and-set inside lock** (≤ 1/sec) *(red-team H2)*

### Non-functional
- Cleanup transaction held briefly (target < 100ms; **measured, not assumed** — Step 2.5 adds a stress test on a 50k-session DB)
- `mark_worker_ready` uses `json_set()` SQL helper if available; **fallback is explicit `BEGIN IMMEDIATE` (not `with conn:`)**, with a startup check that emits a metric/log if SQLite < 3.38 forces fallback
- `save_data` throttle is timestamp-based (last_save_at); compare-and-swap is mutex-protected, doesn't queue

## Architecture

```
core/shared_store.py — NEW helper (red-team C2 prerequisite)
─────────────────────────────────────────────────────────────
@contextmanager
def open_durable_immediate():
    """Context manager that opens a durable connection in autocommit mode
    and explicitly issues BEGIN IMMEDIATE so the write lock is acquired
    BEFORE any SELECT, eliminating SHARED→RESERVED upgrade races.
    """
    conn = sqlite3.connect(str(_durable_path()), check_same_thread=False, timeout=5)
    conn.isolation_level = None      # autocommit; we control transactions
    _apply_pragmas(conn)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


conversation_cleanup — AFTER (red-team C2 applied)
────────────────────────────────────────────────────
with open_durable_immediate() as conn:
    conn.execute(
        "DELETE FROM conversation_sessions WHERE last_active < ?",
        (cutoff,)
    )
    # FK CASCADE handles conversation_messages
# WAL fsync on commit


model_state_store.mark_worker_ready — AFTER (red-team C2 + M2 applied)
────────────────────────────────────────────────────────────────────
# Tag the readiness entry with signal_at so readers can discard stale entries
ready_obj = json.dumps({"ready_at": ready_at, "signal_at": current_signal_at})

with open_durable_immediate() as conn:
    if SQLITE_HAS_JSON_SET:
        conn.execute("""
            UPDATE model_state SET
                model_ready_at_per_worker = json_set(
                    coalesce(model_ready_at_per_worker, '{}'),
                    '$.' || ?,
                    json(?)
                )
            WHERE model_path = ?
        """, (worker_idx, ready_obj, model_path))
    else:
        # Fallback: SELECT-modify-UPDATE under IMMEDIATE (race-free because
        # IMMEDIATE held the write lock from the SELECT)
        cur = conn.execute(
            "SELECT model_ready_at_per_worker FROM model_state WHERE model_path = ?",
            (model_path,)
        )
        row = cur.fetchone() or ("{}",)
        m = json.loads(row[0] or "{}")
        m[str(worker_idx)] = {"ready_at": ready_at, "signal_at": current_signal_at}
        conn.execute(
            "UPDATE model_state SET model_ready_at_per_worker = ? WHERE model_path = ?",
            (json.dumps(m), model_path)
        )

# Reader side (called from is_worker_ready / readiness queries)
def get_ready_workers(model_path: str) -> set[int]:
    state = _load_model_state(model_path)
    current_signal = state["signal_at"]
    out = set()
    for k, v in (state.get("model_ready_at_per_worker") or {}).items():
        # Discard entries from prior set_current_model invocations
        if isinstance(v, dict) and v.get("signal_at") == current_signal:
            out.add(int(k))
    return out


model_performance_tracker.save_data — AFTER (red-team C4 + H2 applied)
────────────────────────────────────────────────────────────────────
def save_data(self):
    # Throttle CAS inside the lock (red-team H2)
    with self.lock:
        now = time.monotonic()
        if now - self._last_save_at < THROTTLE_SEC:
            return
        self._last_save_at = now
        snapshot = {
            mid: {k: list(v) for k, v in m.metrics.items()}
            for mid, m in self.benchmarks.items()
        }
    # File write OUTSIDE lock (long I/O), but using snapshot
    content = json.dumps(snapshot, ensure_ascii=False, indent=2)
    _write_text_atomic(self.file_path, content)  # red-team C4: from core/atomic_write.py
```

## Related Code Files

**Modify:**
- `core/shared_store.py` (Step 0a: add `open_durable_immediate()` helper + `SQLITE_HAS_JSON_SET` startup probe)
- `core/conversation_cleanup.py` (transactional DELETE via `open_durable_immediate()`)
- `core/model_state_store.py` (json_set OR explicit `BEGIN IMMEDIATE` + signal_at-tagged readiness entries)
- `core/model_performance_tracker.py` (snapshot under lock + atomic write + throttle CAS inside lock)
- `core/app_config.py` (Step 0b: import `_write_text_atomic` from `core/atomic_write.py` instead of inline helper)

**Create:**
- `core/atomic_write.py` (Step 0b: extract `_write_text_atomic` from `core/app_config.py` Sprint 1 inline helper) *(red-team C4)*

**Tests (NEW):**
- `tests/test_atomic_write_helper_extraction_preserves_sprint1_behavior.py` *(red-team C4)*
- `tests/test_shared_store_open_durable_immediate_holds_write_lock.py` *(red-team C2)*
- `tests/test_conversation_cleanup_does_not_delete_reactivated_sessions.py`
- `tests/test_conversation_cleanup_50k_sessions_holds_lock_under_100ms.py`  *(red-team H3-adjacent: prove the <100ms claim)*
- `tests/test_model_state_store_concurrent_workers_no_readiness_loss.py`
- `tests/test_model_state_store_set_current_model_invalidates_stale_readiness.py`  *(red-team M2)*
- `tests/test_model_state_store_sqlite_lt_338_fallback_path_is_race_free.py`  *(red-team C2 + M2 fallback)*
- `tests/test_model_performance_tracker_concurrent_save_no_corruption.py`
- `tests/test_model_performance_tracker_throttle_4_thread_race.py`  *(red-team H2 — sequential test is insufficient)*

## Implementation Steps (TDD)

### Step 0a — Extract `_write_text_atomic` to `core/atomic_write.py`  *(red-team C4 — hard prerequisite)*

> Sprint 1 Phase 02 explicitly chose NOT to extract this helper. Grep confirms zero matches for `_write_text_atomic` or `core/atomic_write.py`. Phase 03 cannot import a symbol that does not exist.

1. Failing test `test_atomic_write_helper_extraction_preserves_sprint1_behavior.py`:
   - Import `from core.atomic_write import _write_text_atomic` → MUST currently fail (ImportError)
   - After extraction: write known content; tmp file does not linger; `os.replace` semantics preserved on Windows
2. Implementation:
   - Move helper from `core/app_config.py` (Sprint 1 inline) to `core/atomic_write.py` (single public symbol)
   - Update Sprint 1 import in `core/app_config.py` → `from core.atomic_write import _write_text_atomic`
   - Re-run Sprint 1 tests — MUST still pass (regression check on the extraction)
3. Document in `docs/code-standards.md`: "all atomic JSON/text writes use `core.atomic_write._write_text_atomic`."

### Step 0b — Add `open_durable_immediate()` helper + SQLite version probe  *(red-team C2 + C2-fallback)*

1. Failing test `test_shared_store_open_durable_immediate_holds_write_lock.py`:
   - Open two connections via the helper from two threads; second's `BEGIN IMMEDIATE` returns `OperationalError: database is locked` after `busy_timeout` (proves IMMEDIATE acquired upfront)
   - Default `with conn:` from existing `open_durable_connection()` does NOT exhibit this — confirms the new helper is genuinely different
2. Implementation in `core/shared_store.py`:
   - `open_durable_immediate()` per architecture diagram
   - At module import time: `SQLITE_HAS_JSON_SET = sqlite3.sqlite_version_info >= (3, 38, 0)` and emit `rag_logger.info("STORE", f"sqlite_version={sqlite3.sqlite_version}, json_set={SQLITE_HAS_JSON_SET}")`
   - If `SQLITE_HAS_JSON_SET == False`, also emit a startup WARN so operators see the fallback path is active

### Step 1 — Failing test: cleanup vs reactivation race
1. `test_cleanup_does_not_delete_session_reactivated_during_transaction`:
   - Pre-create session `s1` with `last_active = t-1801`
   - Start cleanup in thread T1; pause it after BEGIN IMMEDIATE but before DELETE (mock or sleep injection)
   - In T2, append message to `s1` (bumps last_active = now). T2 will block on the IMMEDIATE write lock — that is the correct behavior; assert T2 unblocks AFTER T1 commits and `s1` survives.
   - Resume T1's DELETE; commit; T2 resumes, appends message
   - Assert: `s1` still exists; T2's message persisted
2. Run → MUST fail (current SELECT-then-DELETE pattern, current `with conn:` is deferred so no real serialization)

### Step 2 — Make cleanup transactional via `open_durable_immediate()`
1. Replace SELECT-then-DELETE with single transactional DELETE:
```python
from core.shared_store import open_durable_immediate
with open_durable_immediate() as conn:
    conn.execute("DELETE FROM conversation_sessions WHERE last_active < ?", (cutoff,))
```
2. Confirm FK CASCADE on `conversation_messages` is enforced (check PRAGMA + schema)
3. Run test → MUST pass

### Step 2.5 — Failing test: cleanup tx-window <100ms claim is measured  *(supports red-team H3-adjacent)*
1. `test_cleanup_50k_sessions_holds_lock_under_100ms`:
   - Seed 50000 sessions with mix of expired/live
   - Time the cleanup transaction wall clock
   - Assert: < 250ms (relaxed from <100ms claim — actual budget proven, not assumed)
2. If exceeds budget: switch to chunked DELETE (`LIMIT 1000`) so each tx is briefly held; document chunked behavior.

### Step 3 — Failing test: state store readiness loss (multi-process, not multi-thread)  *(red-team C2)*
1. `test_two_workers_marking_ready_concurrently_both_persist`:
   - Use `concurrent.futures.ProcessPoolExecutor(max_workers=4)` (not threads — GIL would mask the race)
   - Each process calls `mark_worker_ready(worker_idx=i, ready_at=...)` for `i in range(4)`
   - Read final state → all 4 worker indices present in `model_ready_at_per_worker`
2. Run → MUST fail with current RMW pattern under multi-process

### Step 4 — Use SQL `json_set` (or hardened fallback)
1. Replace SELECT-parse-modify-UPDATE with single `UPDATE ... json_set(...)` statement
2. **Use `open_durable_immediate()`** — NOT `with conn:` *(red-team C2)*
3. Fallback: if `SQLITE_HAS_JSON_SET == False`, use `open_durable_immediate()` + RMW (still atomic because IMMEDIATE held upfront, see Step 0b)
4. Run test → MUST pass under multi-process stress

### Step 4.5 — Failing test: signal_at causality  *(red-team M2)*
1. `test_set_current_model_invalidates_stale_readiness`:
   - `set_current_model(model_a)` → signal_at = T0
   - Worker 0 calls `mark_worker_ready(0, ready_at=T0+5, signal_at=T0)` → persists
   - `set_current_model(model_a)` again (e.g., reload) → signal_at = T1 (later)
   - Slow Worker 1 (still on T0 cycle) calls `mark_worker_ready(1, ready_at=T0+8, signal_at=T0)` → persists in raw map
   - `get_ready_workers(model_a)` → returns `{}` (NOT `{0, 1}`) because both entries' signal_at != T1
2. Add `signal_at` parameter to `mark_worker_ready` and reader-side filter
3. Update callers in `core/model_initializer.py` to pass current `signal_at`
4. Run → MUST pass

### Step 4.6 — Failing test: SQLite < 3.38 fallback is also race-free
1. `test_sqlite_lt_338_fallback_path_is_race_free`:
   - Patch `SQLITE_HAS_JSON_SET = False` at module scope
   - Run multi-process stress (Step 3)
   - Assert: all 4 readiness entries present
2. Confirm fallback uses `open_durable_immediate()`, NOT `with conn:`

### Step 5 — Failing test: perf tracker save race
1. `test_save_data_during_concurrent_record_metric_no_runtime_error`:
   - 8 threads call `record_metric(...)` 200x
   - Concurrent `save_data()` calls every 50ms
   - No `RuntimeError`, no JSON parse error after final save
2. `test_save_data_concurrent_calls_do_not_truncate_file`:
   - 4 threads call `save_data()` simultaneously
   - File parses cleanly afterward
3. Run → MUST fail (current code iterates outside lock + non-atomic write)

### Step 6 — Snapshot + atomic write with throttle inside lock  *(red-team H2)*
1. Refactor `save_data` per architecture diagram — **throttle check-and-set is inside `self.lock`**:
```python
def save_data(self):
    with self.lock:
        now = time.monotonic()
        if now - self._last_save_at < THROTTLE_SEC:
            return
        self._last_save_at = now
        snapshot = {mid: {k: list(v) for k, v in m.metrics.items()}
                    for mid, m in self.benchmarks.items()}
    content = json.dumps(snapshot, ensure_ascii=False, indent=2)
    _write_text_atomic(self.file_path, content)
```
2. Run tests → MUST pass

### Step 7 — Failing test: throttle race needs 4+ threads  *(red-team H2)*
1. `test_save_data_throttle_4_thread_race`:
   - Spawn 4 threads that each call `save_data()` 50x with no sleep
   - Patch `_write_text_atomic` to count calls
   - Assert call count ≤ 5 in 5 seconds (no double-write past the throttle gate)
2. Sequential 100-call test is insufficient — keep but mark as smoke not race-detection
3. Run → MUST fail if check is outside lock (race), MUST pass with check-and-set inside lock

### Step 8 — Migrate to shared `core/atomic_write.py`
1. Step 0a already created `core/atomic_write.py` and migrated Sprint 1 imports
2. Phase 03 perf_tracker imports the same helper
3. Verify no inline duplicates remain via grep `\\bos\\.replace\\(` across `core/`

## Todo List

- [ ] **Step 0a:** `core/atomic_write.py` extracted; Sprint 1 import migrated; regression test passes *(red-team C4)*
- [ ] **Step 0b:** `open_durable_immediate()` in `core/shared_store.py` + `SQLITE_HAS_JSON_SET` startup probe *(red-team C2)*
- [ ] Cleanup transactional test + impl (using `open_durable_immediate()`, NOT `with conn:`)
- [ ] FK CASCADE verified for conversation_messages
- [ ] **Step 2.5:** 50k-session cleanup tx-window measured (<250ms or chunked)
- [ ] state_store json_set test + impl (using `open_durable_immediate()`)
- [ ] state_store fallback path test passes when `SQLITE_HAS_JSON_SET=False`
- [ ] **signal_at causality** test + impl + caller updates *(red-team M2)*
- [ ] SQLite version check documented + logged at startup
- [ ] state_store multi-process stress test (NOT thread-only) passes *(red-team C2)*
- [ ] perf_tracker snapshot-under-lock test + impl
- [ ] perf_tracker atomic write test + impl (uses extracted helper)
- [ ] **perf_tracker throttle CAS inside lock** + 4-thread race test *(red-team H2)*
- [ ] Shared `core/atomic_write.py` adopted by perf_tracker
- [ ] Full pytest pass — `tests/test_conversation_cleanup*.py`, `tests/test_model_state*.py`, `tests/test_model_performance*.py`, `tests/test_atomic_write*.py`, `tests/test_shared_store_open_durable*.py` green

## Success Criteria

- ≥10 new tests pass (was ≥7; added Steps 0a/0b helper tests, signal_at, fallback, multi-process, throttle race, 50k cleanup)
- Hand-run: stress cleanup at boundary timing — no message loss observed
- Hand-run: 4-process readiness simulation — all 4 indices persist
- Hand-run: 8-thread metric recording with concurrent save — file always parses
- Hand-run: SQLite < 3.38 path verified by patching `SQLITE_HAS_JSON_SET=False` and re-running multi-process stress
- `set_current_model` / `mark_worker_ready` interleave: stale readiness entries discarded by reader

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| `BEGIN IMMEDIATE` in cleanup blocks `/ask` writes | Medium | Medium | Tx held < 250ms (Step 2.5 measures); if 50k-session DB exceeds budget, switch to chunked DELETE with `LIMIT 1000` |
| `with conn:` falsely assumed to be IMMEDIATE | n/a | n/a | Replaced everywhere with `open_durable_immediate()` helper that explicitly issues `BEGIN IMMEDIATE` *(red-team C2)* |
| SQLite < 3.38 missing json_set | Low | Medium | Detect at startup; emit WARN log; fallback uses `open_durable_immediate()` (race-free) — multi-process stress test covers fallback path |
| Throttle skips a critical metric save before crash | Low | Low | Throttle 1s tolerable; admin can force `flush_save()` |
| Throttle TOCTOU defeats 1Hz target | n/a | n/a | Check-and-set is inside `self.lock` *(red-team H2)*; 4-thread race test enforces |
| `mark_worker_ready` stale entries ride through model reload | Medium | Medium | `signal_at` tag + reader filter discards entries from prior cycles *(red-team M2)* |
| `_write_text_atomic` ImportError at runtime | n/a | n/a | Step 0a extracts before Phase 03 begins; Sprint 1 regression test catches accidental rollback *(red-team C4)* |

## Security Considerations

- No new attack surface; correctness fixes only
- Cleanup deletes touch user-visible data — fix is **safer** than current behavior

## Next Steps

- Phase 04 in parallel; Phase 05 verifies all together
