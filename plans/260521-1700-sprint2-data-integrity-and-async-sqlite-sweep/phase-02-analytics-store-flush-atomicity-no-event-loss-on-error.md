# Sprint 2 Phase 02 — analytics_store.flush Atomicity (No Event Loss On Insert Failure)

**Created:** 2026-05-21
**Status:** pending
**Priority:** Critical (silent telemetry data loss)
**Closes:** Critical-5 (only after wiring `AnalyticsBuffer` into the production telemetry path — see Step 0.1 below)
**TDD:** Yes

## Context Links

- Defect: `core/analytics_store.py:70-87` — buffer cleared at line 72 BEFORE `executemany`. Insert failure = events lost.
- Background thread: `_run` at line 95-97 swallows exceptions silently
- Production analytics path: `routes/analytics.py:26 _analytics_store: List[Dict] = []` (in-memory list, lost on restart, oldest-trimmed at `_max_store_size = 10000`)
- Sprint 2 overview: `sprint2-data-integrity-async-sqlite-tdd-overview.md`

> **Red Team M1 applied:** the existing `AnalyticsBuffer` class (target of every test below) has **zero callers in production** — verified by grep. Production uses `routes/analytics.py:26` in-memory list. Step 0.1 wires `AnalyticsBuffer` into `record_query` so the rest of the phase actually closes Critical-5.

> **Red Team H5 applied:** retry-then-drop is still a quieter form of silent loss. Decision (option b): keep drop-and-counter design, but add an **alarming threshold** on `_dropped_count` and require **product-owner sign-off** that the retry budget is acceptable for the telemetry SLO. Sign-off recorded in Step 7 deliverable. If product owner rejects, switch to option (a) durable `_pending_failed` SQLite table.

## Overview

`flush()` clears the in-memory buffer, then runs `executemany`. If insert raises (lock timeout, schema drift, disk full) the events are gone. `_run` swallows the exception. No counter, no log, no recovery → silent data loss.

## Key Insights

- Pattern: take-then-insert vs insert-then-clear. The latter is correct.
- Exception swallow in `_run` was intentional (don't crash daemon thread) but combined with pre-clear = silent loss
- Need observability hook: a counter or metric showing "events dropped"
- WAL-shadow alternative: stage to a `_pending_failed` table for retry — reserved as fallback if product-owner rejects retry-budget SLO (Step 0.5; validation Q1 chose drop-with-counter, so this fallback is shelved for Sprint 2)
- **`self._buffer` is `collections.deque` (line 39). `del self._buffer[:N]` raises `TypeError` — slice operations are not supported on deque.** Use `popleft()` loop OR switch to `list`. Plan uses `popleft()` loop to keep deque's append-thread-safety.
- **Default `deque()` has no `maxlen` → unbounded growth under sustained insert failure.** Set `maxlen` so overflow drops oldest deterministically AND increments counter.
- **Retry `time.sleep(...)` does not honor `self._stop`. Daemon thread cannot drain on shutdown.** Use `self._stop.wait(seconds)` so SIGTERM short-circuits retries.
- **`AnalyticsBuffer` has zero production callers — verified by grep.** Step 0.1 wires it into `routes/analytics.py.record_query` or this entire phase fixes dead code.

## Requirements

### Functional
- **Step 0.1 wiring:** `routes/analytics.py.record_query` writes to `AnalyticsBuffer.record(...)` (durable) in addition to / replacement of the in-memory list. Migration tests confirm production path actually persists. **Validation Q4 (2026-05-21): dual-write retained through Sprint 2; in-memory list retirement deferred to Sprint 3.**
- `flush()` clears buffer ONLY after successful `commit()`
- Insert failure → buffer retains events for next flush attempt (up to `maxlen` to prevent unbounded growth)
- If retry cap (e.g. 3) exhausted → drop with `rag_logger.error` + bump counter `analytics_dropped_events_total`
- Counter exposed via `get_stats()` — **gated behind admin auth from day one** (NOT exposed on public `/api/analytics/overview`)
- Buffer overflow (deque hit `maxlen` while flush is failing) → oldest event evicted + counter incremented + WARN log throttled to 1/min
- Daemon shutdown drain MUST honor a deadline; on exhaustion, persist remaining buffer to `analytics_buffer.unflushed.jsonl` for next-start recovery

### Non-functional
- No new lock contention: existing `self._lock` covers buffer access
- Backoff between retries uses `self._stop.wait(seconds)`, NOT `time.sleep` (so SIGTERM unblocks)
- Caller (`record()`) unaffected — append remains O(1) under brief lock
- Buffer `maxlen` chosen so that at peak production RPS × max-outage-window, memory cost < 50MB (default `maxlen=10000` → ~5MB)

## Architecture

```
flush() — BEFORE
─────
with self._lock:
    pending = list(self._buffer)
    self._buffer.clear()        ← clear BEFORE insert
try:
    cur.executemany(...)
    conn.commit()
except: pass                    ← events lost

flush() — AFTER (red-team C1 + C3 + H4 applied)
─────
# 1. Snapshot under lock — do NOT mutate buffer yet
with self._lock:
    pending = list(self._buffer)   ← copy, don't clear
if not pending:
    return True
# 2. Retry with stop-aware backoff
attempts = 0
last_exc = None
while attempts < MAX_RETRIES:
    try:
        cur.executemany(...)
        conn.commit()
        # 3. Clear ONLY pending count via popleft (deque has no slice support)
        with self._lock:
            for _ in range(len(pending)):
                if not self._buffer:
                    break
                self._buffer.popleft()
        return True
    except sqlite3.OperationalError as e:
        last_exc = e
        attempts += 1
        # _stop.wait honors SIGTERM-induced shutdown; time.sleep does not
        if self._stop.wait(BACKOFF_MS[attempts] / 1000):
            return False  # shutdown signaled mid-retry
# Out of retries: drop pending and log
self._dropped_count += len(pending)
rag_logger.error("ANALYTICS",
    f"Dropped {len(pending)} events after {MAX_RETRIES} retries: {last_exc}")
with self._lock:
    for _ in range(len(pending)):
        if not self._buffer:
            break
        self._buffer.popleft()
return False

__init__ — AFTER (red-team C3 applied: bound the deque)
─────
self._buffer: Deque[Dict[str, Any]] = deque(maxlen=BUFFER_MAXLEN)  # default 10000
# Override append in record() to count overflow:
def record(self, event: dict) -> None:
    with self._lock:
        if len(self._buffer) == self._buffer.maxlen:
            self._dropped_count += 1
            self._overflow_warn_throttled()  # 1/min WARN log
        self._buffer.append(event)  # deque drops oldest automatically when full

shutdown drain — AFTER (red-team H4 applied)
─────
def shutdown(self, deadline_s: float = 5.0) -> None:
    self._stop.set()
    self._flusher.join(timeout=deadline_s)
    remaining = max(0.0, deadline_s - <elapsed>)
    self.flush(deadline_s=remaining)  # bounded final attempt
    # If buffer still non-empty, persist to disk for next-start recovery
    with self._lock:
        leftovers = list(self._buffer)
    if leftovers:
        _write_unflushed_jsonl(self.UNFLUSHED_PATH, leftovers)
        rag_logger.error("ANALYTICS",
            f"Persisted {len(leftovers)} unflushed events to {self.UNFLUSHED_PATH}")
```

## Related Code Files

**Modify:**
- `core/analytics_store.py` (rewrite `flush`, add `_dropped_count`, add bounded `deque(maxlen=...)`, replace `time.sleep` with `self._stop.wait`, add `get_stats()` method, add `shutdown(deadline_s)` with unflushed-jsonl persistence)
- `routes/analytics.py` (Step 0.1: wire `record_query` to call `analytics_buffer.record(...)` so production telemetry actually flows through the durable path; in-memory list dual-write retained — validation Q4)
- `routes/api_v1.py` (expose `/api/v1/analytics/stats` admin-gated endpoint that returns `get_stats()`; do NOT extend `/api/analytics/overview`)

**Tests (NEW):**
- `tests/test_analytics_store_flush_keeps_events_on_insert_failure.py`
- `tests/test_analytics_store_flush_retries_with_backoff.py`
- `tests/test_analytics_store_flush_logs_and_counts_after_retry_exhaustion.py`
- `tests/test_analytics_store_flush_clears_buffer_only_on_success.py`
- `tests/test_analytics_store_concurrent_record_during_flush_no_data_race.py`
- `tests/test_analytics_store_buffer_maxlen_drops_oldest_and_counts.py`  *(red-team C3)*
- `tests/test_analytics_store_shutdown_during_retry_returns_promptly.py`  *(red-team H4)*
- `tests/test_analytics_store_shutdown_persists_unflushed_to_disk.py`  *(red-team H4)*
- `tests/test_analytics_store_stats_endpoint_requires_admin.py`  *(red-team H1)*
- `tests/test_routes_analytics_record_query_writes_to_durable_buffer.py`  *(red-team M1 — wiring proof)*

## Implementation Steps (TDD)

<!-- Updated: Validation Session 1 - inline helper-adoption preface added per Q3 -->
### Step 0.0 — Helper-adoption preface (inline-or-import from Phase 03 Step 0a/0b)  *(validation Q3)*

> **Why this step exists:** Phases 01-04 may run in parallel after Phase 03 Step 0a + 0b land. To avoid serializing on Phase 03's PR, this phase imports `_write_text_atomic` from `core/atomic_write.py` AND uses `open_durable_immediate()` from `core/shared_store.py`. If those symbols are not yet merged when this phase opens its PR, inline the extractions here (idempotent — second author's PR will land as no-op). Keeps red-team C2 + C4 closures intact regardless of merge order.

1. `try: from core.atomic_write import _write_text_atomic` — if ImportError, run Phase 03 Step 0a inline (extract helper from `core/app_config.py` Sprint 1 inline form).
2. `try: from core.shared_store import open_durable_immediate` — if ImportError, run Phase 03 Step 0b inline (add helper + `SQLITE_HAS_JSON_SET` startup probe).
3. Re-run Sprint 1 atomic-write regression test if Step 0a was inlined here. Re-run Phase 03 Step 0b lock-holding test if Step 0b was inlined here.

### Step 0.1 — Wire `AnalyticsBuffer` into the production telemetry path  *(red-team M1)*

> **Why this step exists:** grep across `routes/` and `core/` returns zero callers for `AnalyticsBuffer`. The remainder of Phase 02 fixes correctness on a class no production code uses. Without this step, "Critical-5 closed" is a false claim.

1. Failing test `test_routes_analytics_record_query_writes_to_durable_buffer.py`:
   - Spin up FastAPI test client
   - POST `/ask` with a tracked query
   - Assert: `analytics_buffer.get_stats()["buffer_size"] >= 1` AND a row appears in the underlying SQLite within 2s
2. Implementation:
   - In `routes/analytics.py.record_query` (or its replacement seam in `core/analytics.py`), call `analytics_buffer.record({...})` alongside the existing in-memory list write (dual-write so existing `get_analytics_store()` consumers keep working this sprint).
   - Sprint 3 follow-up may remove the in-memory list once dashboards switch to the durable backend.
3. Run test → MUST pass. Run existing analytics tests → MUST pass (dual-write must not break consumers).

### Step 0.5 — Product-owner sign-off on retry budget  *(red-team H5, validation Q1 — DECIDED)*

> **Validation Session 1 (2026-05-21) outcome:** product owner accepts **drop-with-counter + alarming**. `_pending_failed` SQLite table is NOT pursued in Sprint 2. Sign-off captured in this step's deliverable below.

1. Open `reports/sprint2-phase02-retry-budget-product-owner-signoff.md` with:
   - Retry: 3 attempts, backoff `[50, 200, 800]` ms (~1.05s window per flush)
   - Drop-then-log-then-counter on exhaustion
   - Buffer cap: `maxlen=10000` events; oldest evicted on overflow + counter increment
   - Worst-case hourly drop at 50 RPS sustained outage = 180000 events
   - **SLO decision (recorded 2026-05-21):** drop-with-counter accepted; `_pending_failed` table NOT required for Sprint 2
   - Alarming threshold: WARN when `_dropped_count` increments > 0 over any 5-min window (alerts ops to investigate)
2. Record the decision verbatim in the report along with the validation-session reference (`sprint2-overview Validation Log Session 1 Q1`).
3. Implementation proceeds with drop-with-counter; `_pending_failed` table reserved as Sprint 3 follow-up only if production-observed `_dropped_count` exceeds tolerance.

### Step 1 — Failing test: keep events on failure
1. `test_flush_keeps_events_in_buffer_when_insert_raises`:
   - Insert 5 events
   - Patch `cursor.executemany` to raise `sqlite3.OperationalError("locked")`
   - Call `flush()` → returns False
   - `len(self._buffer) == 5` (events still there)
2. Run → MUST fail

### Step 2 — Implement clear-on-success via `popleft()` loop  *(red-team C1)*
1. Refactor `flush()` per architecture diagram
2. **Critical: use `for _ in range(len(pending)): self._buffer.popleft()` under `self._lock`** — `del self._buffer[:N]` raises `TypeError` because `self._buffer` is `collections.deque`. Verified locally.
3. Run test → MUST pass (assert no `TypeError` in test output)

### Step 3 — Failing test: retry with stop-aware backoff  *(red-team H4)*
1. `test_flush_retries_three_times_with_exponential_backoff`:
   - Patch `executemany` to raise twice then succeed
   - Time the call; assert backoff timing approximately matches schedule (50+200ms ± tolerance)
   - Final state: buffer empty (success on 3rd try)
2. `test_flush_returns_promptly_when_stop_set_during_retry_sleep`:
   - Patch `executemany` to always raise
   - Start `flush()` in thread T1
   - From T2 set `self._stop` after 30ms
   - Assert: `flush()` returns False within 100ms (not 1050ms)
3. Run → MUST fail

### Step 4 — Implement retry loop using `_stop.wait`
1. `MAX_RETRIES = 3`, `BACKOFF_MS = [0, 50, 200, 800]`
2. Replace `time.sleep(...)` with `if self._stop.wait(BACKOFF_MS[attempts] / 1000): return False`
3. Run tests → MUST pass

### Step 5 — Failing test: drop after retries
1. `test_flush_logs_error_and_increments_counter_after_retry_exhaustion`:
   - Patch to always raise
   - Call `flush()`
   - `self._dropped_count == 5` (or N events)
   - Buffer now empty (drop after retries to prevent unbounded growth)
   - Log captured: ERROR with count + final exception
2. `test_dropped_count_exposed_via_get_stats`
3. Run → MUST fail

### Step 6 — Implement drop + counter + stats
1. Add `self._dropped_count = 0` in `__init__`
2. After retry loop exhausts, increment + log + clear via popleft loop
3. Add `def get_stats(self) -> dict: return {"buffer_size": len(self._buffer), "dropped": self._dropped_count}`
4. Run tests → MUST pass

### Step 6.5 — Failing test: bounded buffer + admin-gated stats  *(red-team C3 + H1)*
1. `test_buffer_maxlen_drops_oldest_and_counts`:
   - Construct `AnalyticsBuffer(maxlen=100)`
   - Patch flush to fail forever
   - Call `record()` 200x → `len(buffer) == 100`, `dropped_count >= 100`, WARN log appears at most once per minute
2. `test_stats_endpoint_requires_admin`:
   - GET `/api/v1/analytics/stats` without admin → 401/403
   - GET with admin token → 200 with `{buffer_size, dropped}`
   - Confirm `/api/analytics/overview` does NOT include `dropped` or `buffer_size` (counter must not leak unauthenticated)
3. Implement → MUST pass

### Step 7 — Failing test: concurrent record during flush
1. `test_concurrent_record_during_flush_does_not_lose_either_call`:
   - 10 threads call `record()` 100x each (1000 total)
   - Background thread calls `flush()` repeatedly with brief sleeps
   - After 2s: `flush()` final → 0 events left in buffer + DB
   - `db_count + dropped == 1000`
2. Run → exposes any data race between record's `append` and flush's popleft

### Step 8 — Verify lock granularity
1. `record()` MUST hold `self._lock` for the entire `len() + maxlen-check + append` sequence (overflow counter must be in lock)
2. `flush()` popleft loop also under lock
3. Insert itself runs WITHOUT lock (long I/O — would block records)
4. Adjust if test fails

### Step 9 — Failing test: shutdown drain  *(red-team H4)*
1. `test_shutdown_during_retry_returns_promptly`:
   - Start writer thread doing `record()` continuously
   - Patch `executemany` to always raise
   - Call `shutdown(deadline_s=2.0)`
   - Assert: returns within 2.5s (NOT blocked on full retry loops × pending events)
2. `test_shutdown_persists_unflushed_to_disk`:
   - Same setup, but after shutdown read `analytics_buffer.unflushed.jsonl`
   - Assert: file exists; line count + DB count + counter == events recorded
3. Run → MUST fail

### Step 10 — Implement bounded shutdown drain
1. Add `shutdown(deadline_s: float = 5.0)` per architecture diagram
2. Track elapsed; pass remaining budget to final `flush()`
3. On non-empty buffer: write `analytics_buffer.unflushed.jsonl` (one event per line) via the shared `_write_text_atomic` helper from Sprint 1 Phase 02 / Sprint 2 Phase 03 Step 0.

### Step 11 — Recovery on next start *(carries forward unflushed events)*
1. On `AnalyticsBuffer.__init__`, if `analytics_buffer.unflushed.jsonl` exists, read each line into `self._buffer`, then rename file to `.recovered.{timestamp}` for forensics.
2. Test `test_unflushed_jsonl_replayed_on_restart` covers happy path and partial-line recovery.

## Todo List

- [ ] **Step 0.0:** `_write_text_atomic` + `open_durable_immediate()` adopted from Phase 03 Step 0a/0b (or inlined here if not yet merged) *(validation Q3)*
- [ ] **Step 0.1:** `AnalyticsBuffer` wired into `routes/analytics.py.record_query` — dual-write retained through Sprint 2 *(red-team M1, validation Q4)*
- [ ] **Step 0.5:** Product-owner sign-off recorded — retry-budget decision: drop-with-counter + alarming (Sprint 2 baseline; `_pending_failed` table NOT pursued) *(red-team H5, validation Q1)*
- [ ] Test `test_flush_keeps_events_in_buffer_when_insert_raises` written, failing
- [ ] `flush()` clears only on success — implementation uses `popleft()` loop, not `del[:N]` *(red-team C1)*
- [ ] Test `test_flush_retries_three_times_with_exponential_backoff` written, failing
- [ ] Retry loop implemented with `_stop.wait` (NOT `time.sleep`) *(red-team H4)*
- [ ] Test `test_flush_returns_promptly_when_stop_set_during_retry_sleep` passes
- [ ] Test `test_flush_logs_error_and_increments_counter_after_retry_exhaustion` written
- [ ] Counter + `get_stats()` added
- [ ] **Bounded buffer:** `deque(maxlen=10000)` + overflow counter + 1/min WARN throttle *(red-team C3)*
- [ ] Stats endpoint `/api/v1/analytics/stats` admin-gated; `/api/analytics/overview` does NOT expose `dropped`/`buffer_size` *(red-team H1)*
- [ ] Concurrent test passes
- [ ] Shutdown drain: `test_shutdown_during_retry_returns_promptly` + `test_shutdown_persists_unflushed_to_disk` pass *(red-team H4)*
- [ ] Recovery: `test_unflushed_jsonl_replayed_on_restart` passes
- [ ] Existing `tests/test_analytics_sqlite_buffer.py` still passes

## Success Criteria

- 10 new tests pass (was 5; added M1 wiring, C3 maxlen, H4 shutdown + recovery, H1 admin-gating)
- Hand-run: lock the analytics DB externally, generate events, observe retries in logs, unlock, observe successful flush + counter zero increment
- Hand-run: SIGTERM the process during a sustained insert-failure window → unflushed jsonl exists with all events; restart → events replay
- `get_stats()` exposes `dropped` only on admin-gated endpoint
- Production grep: `routes/analytics.py.record_query` writes to `analytics_buffer.record(...)`; in-memory list dual-write retained for backward compat

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Retry loop blocks daemon thread > expected | Medium | Low | Backoff tuned via `_stop.wait` so SIGTERM unblocks; retries bounded ~1s total *(red-team H4)* |
| Buffer growth during long failure window | High | Medium | `deque(maxlen=10000)` caps memory; oldest evicted + counter incremented; ~5MB peak *(red-team C3)* |
| Slice-delete index race with concurrent appends | n/a | n/a | Replaced with `popleft()` loop under lock; deque doesn't support slice-delete anyway *(red-team C1)* |
| Phase 02 fixes unused module → Critical-5 unclosed | High | Critical | Step 0.1 wires `AnalyticsBuffer` into production `record_query` *(red-team M1)* |
| Drop-with-counter is a quieter silent loss | Medium | Medium | Step 0.5 product-owner sign-off recorded; alarming threshold on `_dropped_count`; `_pending_failed` table NOT pursued in Sprint 2 *(red-team H5, validation Q1)* |
| Counter exposes DoS oracle to unauthenticated attackers | High | High | Stats endpoint admin-gated from day one *(red-team H1)* |
| Process killed before drain completes → events lost without trace | Medium | Medium | Bounded shutdown drain + persist to `unflushed.jsonl` + replay on next start *(red-team H4)* |

## Security Considerations

- Dropped-event counter is a **DoS oracle** for any attacker who can hold an analytics-DB lock — combined with retry latency, exposing the counter unauthenticated lets the attacker tune attack rate live. Counter MUST be admin-gated. *(red-team H1)*
- Do NOT extend the existing public `/api/analytics/overview` (`routes/analytics.py:63`) — it is the only analytics endpoint without `ADMIN_DEP`. New stats live on `/api/v1/analytics/stats` with explicit `Depends(require_admin)`.
- Log message MUST NOT echo event payload (may contain user query — PII)
- `analytics_buffer.unflushed.jsonl` may contain user-query telemetry; restrict file mode to 0600; rotate via `.recovered.{ts}` rename so admins can audit without unbounded retention.

## Next Steps

- Phases 03, 04 run in parallel
