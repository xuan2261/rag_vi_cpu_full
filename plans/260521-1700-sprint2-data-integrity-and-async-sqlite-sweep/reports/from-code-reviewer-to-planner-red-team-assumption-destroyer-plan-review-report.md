# Red-Team Plan Review — Sprint 2 (Assumption Destroyer)

**Reviewer perspective:** Assumption Destroyer (skeptic — unstated dependencies, false "will work" claims, missing error paths, integration assumptions)
**Plan:** `plans/260521-1700-sprint2-data-integrity-and-async-sqlite-sweep/`
**Date:** 2026-05-21

## Summary

8 findings. 2 Critical (plan won't run as written), 4 High, 2 Medium.

---

## Finding 1: `del self._buffer[:N]` will TypeError — buffer is a `deque`, not a list

- **Severity:** Critical
- **Location:** Phase 02, "Architecture" diagram + Steps 2, 3, 7
- **Flaw:** Plan refactor uses `del self._buffer[:len(pending)]` to clear only successfully flushed events (lines 62, 71 of phase-02). `self._buffer` is `collections.deque` per `core/analytics_store.py:39` (`from collections import deque` … `self._buffer: Deque[...] = deque()`). `deque` does **not** support slice deletion.
- **Failure scenario:** First call to `flush()` on success path raises `TypeError: sequence index must be integer, not 'slice'`. Every flush fails. All telemetry events accumulate in memory (until OOM) — far worse than the bug being fixed.
- **Evidence:**
  - `core/analytics_store.py:21` — `from collections import deque`
  - `core/analytics_store.py:39` — `self._buffer: Deque[Dict[str, Any]] = deque()`
  - Verified empirically: `python -c "from collections import deque; d=deque([1,2,3]); del d[:2]"` → `TypeError: sequence index must be integer, not 'slice'`
  - Phase-02 line 62, 71 both prescribe `del self._buffer[:len(pending)]`
- **Suggested fix:** Two viable options:
  1. Switch buffer to `list` (acceptable — current code only uses `append` + `clear` + iteration).
  2. Use `for _ in range(len(pending)): self._buffer.popleft()` — works on deque, FIFO-preserving, O(N).
  Add a unit test that records during flush is not lost (which Step 7 attempts), but make it actually run.

---

## Finding 2: `time.time_ns()` cannot be stored in REAL column without precision loss — plan's "verify column is INTEGER" is wrong

- **Severity:** Critical
- **Location:** Phase 04, Step 9 "`time.time_ns()` for timestamp"
- **Flaw:** Step 9 says "Switch from `time.time()` to `time.time_ns()` for timestamp resolution… Verify schema column is INTEGER large enough." The schema column is **`REAL`**, not INTEGER (`core/shared_store.py:53` — `timestamp REAL NOT NULL`). `time.time_ns()` returns ~1.78×10^18, which exceeds the 53-bit float64 mantissa: roundtrip via `float()` truncates ~9 bits (~256 ns).
- **Failure scenario:** New rows insert with timestamp loosely quantized to ~256 ns; for back-to-back same-thread inserts inside a transaction this still collides. Plan claims "defensive — even though seq is now authoritative" but the existing `get_history` query at `core/conversation_memory.py:300-302` orders by `(timestamp, id)` and is NOT in the scope of this phase's `get_context` change. Other consumers of `conversation_messages.timestamp` (analytics, debug exports) silently lose the resolution they were promised. Storing a multi-decade-future int in a column the rest of the system reads as Unix-seconds-float will also produce nonsense human timestamps in dashboards.
- **Evidence:**
  - `core/shared_store.py:53` — `timestamp  REAL NOT NULL`
  - Verified: `python -c "import time; t=time.time_ns(); print(t == int(float(t)))"` → `False` (precision lost)
  - `core/conversation_memory.py:300-302` — `get_history` still orders by `timestamp ASC, id ASC` (out of phase-04 scope)
- **Suggested fix:** Either (a) drop Step 9 — `seq` is now authoritative, no need to touch timestamp; or (b) add a real schema migration that introduces `timestamp_ns INTEGER` alongside the existing `REAL` column, plus PRAGMA `user_version` bump. Cut "defensive" framing.

---

## Finding 3: `with conn:` ≠ `BEGIN IMMEDIATE` — race window survives

- **Severity:** High
- **Location:** Phase 03 architecture (line 47, line 113-117); Phase 04 architecture (line 44) and Step 5
- **Flaw:** Multiple phase architectures depend on `with conn:` providing `BEGIN IMMEDIATE`. Sqlite3 default `isolation_level=''` makes the context manager open `BEGIN` (deferred) on first DML — the write lock is taken only at the first INSERT/UPDATE/DELETE. For Phase 04's `SELECT max(seq) … then INSERT`, the SELECT runs in deferred mode and another connection can SELECT the same max(seq) before our INSERT acquires RESERVED. Two concurrent same-session calls assign identical `seq` values; INSERT succeeds for both → seq collision.
- **Failure scenario:**
  - Phase 04 "test_10_threads_same_session_no_seq_collision" passes inconsistently because all 10 threads share one process and SQLite serialises writes via busy_timeout. The race surfaces under multi-worker uvicorn (which Sprint 2 line 34 says "module promises it") or under fast retries: same session_id, two workers, both compute `max(seq)+1 = K`, both INSERT, no collision detected since `seq` has no UNIQUE constraint.
  - Phase 03 cleanup: between `with conn:` and the DELETE, the deferred transaction does not block another connection from inserting messages into the to-be-deleted session. Cleanup still deletes parent → CASCADE drops the just-inserted message.
- **Evidence:**
  - `core/shared_store.py:143` — `sqlite3.connect(str(path), check_same_thread=False, timeout=5)` (no `isolation_level=None`)
  - Verified: default `isolation_level` returns `''` (deferred), not `'IMMEDIATE'`
  - Phase 04 Step 5 hand-waves "use explicit BEGIN IMMEDIATE or `with conn:` (autocommit + IMMEDIATE if `isolation_level=None`)" — current connections do **not** set `isolation_level=None`, so `with conn:` does **not** give IMMEDIATE
  - SQLite-CREATE has no UNIQUE on `(session_id, seq)`: `core/shared_store.py:48-57` — only PK on `id`
- **Suggested fix:** Either (a) explicit `conn.execute("BEGIN IMMEDIATE")` at the top of every transactional block in phases 03/04; or (b) flip `open_durable_connection` to `isolation_level=None` and manage transactions manually. Add `UNIQUE(session_id, seq)` constraint as a belt-and-braces defense — collision on insert becomes a loud error rather than silent corruption.

---

## Finding 4: Retry-then-drop is still silent data loss — closing Critical-5 by widening the loss window only

- **Severity:** High
- **Location:** Phase 02, "Key Insights" line 24 + Step 5 + Step 6
- **Flaw:** Plan rejects WAL-shadow staging as "overkill", chooses to drop events after 3 retries with 1.05s total backoff. Critical-5's failure mode is **silent data loss on insert failure**. Replacing "lost on first insert failure" with "lost after 3 attempts at 50/200/800ms" is the same class of failure with a smaller probability — not a closure.
- **Failure scenario:** Production scenario where Critical-5 was raised: SQLite locked because of long-running cleanup or migration. 1.05s of backoff is well below the cleanup transaction window envisioned in Phase 03 (Risk table line 194 says "Tx held < 100ms" but this is unverified — bulk DELETE across thousands of rows can hold 5+ seconds easily). Analytics drops events, counter increments silently, ops never sees user impact because dropped count is an internal counter. Critical-5 reopens at the next audit.
- **Evidence:**
  - Phase 02:24 "WAL-shadow alternative: stage to a `_pending_failed` table for retry — overkill for Sprint 2; add log + counter only"
  - Phase 02:67 backoff = `[0, 50, 200, 800]` ms → max ~1.05s total
  - Phase 03:194 cleanup transaction tx-window claim "< 100ms" — no measurement attached, no chunked DELETE in the Step 2 implementation (which uses single `DELETE … WHERE last_active < ?` regardless of cardinality)
- **Suggested fix:** Either (a) accept the loss budget explicitly with product owner sign-off — document "telemetry events MAY drop on prolonged DB unavailability; threshold = 1 second" in `docs/code-standards.md`; or (b) add the `_pending_failed` table now — it is ~30 LOC and closes the finding instead of reducing it. The current plan does not eliminate Critical-5; it only changes its bug report.

---

## Finding 5: Phase 01 audit table is `...`-incomplete + threadpool starvation unaddressed

- **Severity:** High
- **Location:** Phase 01 "Architecture" table (line 71 ends with `...`), Step 1 enumeration, Risk Assessment row 3
- **Flaw:** The audit table that drives Step 3 wrapping has placeholder `...` at row 6 — only 5 routes are explicitly listed and those entries themselves are ad-hoc (e.g. `routes/embedding_migration_routes.py | many`). The Critical-10 fix is "wrap every async handler that calls a store"; the plan defers full enumeration to implementation time. Plus the default ThreadPoolExecutor (`min(32, cpu+4)` workers) becomes the new bottleneck — wrapping 30 concurrent store mutations exhausts the pool before phase-05's health probe gets a slot. Risk-row 3 acknowledges this with mitigation "consider dedicated executor" — no concrete action, no test.
- **Failure scenario:**
  - At merge: AST test passes because BLOCKING_FUNCS is hand-maintained; an unwrapped call site whose function name isn't in BLOCKING_FUNCS slips through. Critical-10 reopens for any store added after this sprint.
  - At runtime: phase-05 stress test launches 30 tasks against the default pool. With ~8 worker threads (typical container) and 30 SQLite writes blocking ~50ms each (synchronous=FULL fsync on Windows can be 30-200ms depending on disk), the queue depth exceeds threads. Health probe also dispatches via `asyncio.to_thread` (because Phase 01 wraps health-touching code paths) → probe also queued → SLA violation that Phase 05 step 4 attributes to the wrong root cause.
- **Evidence:**
  - Phase 01 line 71 — `| ... | (full enumeration in Step 1) | | | |`
  - `routes/ask_streaming_handler.py:389` — only one existing `asyncio.to_thread` call in `routes/`; verified via `grep -n "to_thread" routes/`
  - Phase 01 Step 2 BLOCKING_FUNCS = hardcoded set; aliased / `getattr`-style imports bypass detection
  - Risk row 3 mitigation "consider dedicated executor" — never operationalised in implementation steps
- **Suggested fix:** Move the audit out of "Step 1" placeholder into a real artifact at planning time (run grep against `routes/`, count concrete sites, fill the table). Add a dedicated `concurrent.futures.ThreadPoolExecutor(max_workers=N)` to `core/async_helpers.py` and wire `to_thread_safe` to use it — sized to expected concurrent SQLite operations (~16) and isolated from FastAPI's default pool so health probes don't queue behind store writes. Add a stress test in Phase 05 that distinguishes "to_thread routed correctly" from "pool large enough" — current single SLA assertion conflates both.

---

## Finding 6: Phase 05 test-count gate `≥573` doesn't reconcile with Sprint 1's own targets

- **Severity:** High
- **Location:** Phase 05 "Requirements" line 25, "Acceptance for Sprint 2" line 62
- **Flaw:** Sprint 2 overview claims base = 548 and total floor 573 (548 + Sprint 1 + Sprint 2 ≥ 25). Sprint 1's own overview (`plans/260521-1530-sprint1-critical-fixes/sprint1-critical-fixes-production-blocking-tdd-overview.md:166-167`) says **"≥535 tests floor"** post-Sprint-1 with **"≥47 total"** added. 535 + 47 = 582 → Sprint 1 alone should land above 582, making 573 a regressive floor. Either base=548 is stale (pre-Sprint-1) or one of the planning numbers is wrong; in either case the gate is meaningless because it admits a result that loses tests.
- **Failure scenario:** Phase 05 Step 2 runs `pytest` and asserts ≥573. Implementation deletes 10 tests by accident; total drops to 575; gate passes trivially. Or Sprint 1 lands 580 tests; Sprint 2 plan assumes 548 base; phase-05 floor still passes regardless of whether Sprint 2 added the promised ≥25.
- **Evidence:**
  - Sprint 2 phase-05 line 25 — `(≥573 tests = 548 base + Sprint 1 + Sprint 2)`
  - Sprint 2 overview line 62 — `≥548 + Sprint 2 new ≥ 25`
  - Sprint 1 overview line 166-167 — `Phase 06 acceptance criteria revised: "11 step gates, ≥535 tests floor"… ≥47 total`
  - The pre-Sprint-2 actual count is unverified — plan never grounds the 548 number against `pytest --collect-only`
- **Suggested fix:** Pin the gate to `current_count + Sprint2_new` where `current_count = pytest --collect-only` run **at start of Sprint 2 implementation**. Record the count in phase-05 step-1 (pre-merge env check). Failing that, drop the absolute number and assert `tests_after - tests_before ≥ 25` only.

---

## Finding 7: `save_data` throttle has TOCTOU; throttle defeated under contention

- **Severity:** Medium
- **Location:** Phase 03 "Architecture" line 70-75 (the `save_data` AFTER block)
- **Flaw:** Throttle check + `_last_save_at` assignment runs **outside** `self.lock`:
  ```
  now = time.monotonic()
  if now - self._last_save_at < THROTTLE_SEC: return
  self._last_save_at = now
  with self.lock: snapshot = ...
  ```
  Two concurrent calls both read stale `_last_save_at`, both pass, both proceed to write. Atomic write keeps the file from corruption, but throttle's stated job — "1Hz write rate" — is not enforced.
- **Failure scenario:** 8-thread metric storm (matches Phase 05 attack-4) hits `save_data` at the same instant. All 8 read `_last_save_at = T-2.0`, all 8 advance, all 8 fsync within 50ms. Disk thrash + threadpool occupied. Throttle test (Step 7) passes because the test is sequential (`for _ in range(100): save_data()`) but production race is unprotected.
- **Evidence:**
  - Phase 03 architecture lines 70-75 — throttle check before `with self.lock:`
  - `core/model_performance_tracker.py:78` — `self.lock = threading.Lock()` (not RLock)
  - Step 7 test uses sequential calls in a single thread — does not exercise the race
- **Suggested fix:** Move throttle check inside the lock OR use an atomic compare-and-swap (`threading.Lock`-protected `_last_save_at`) before the snapshot. Either way, the throttle test must spawn ≥4 threads to actually validate the contract.

---

## Finding 8: `mark_worker_ready` json_set fix doesn't resolve concurrent-with-`set_current_model` reset race

- **Severity:** Medium
- **Location:** Phase 03 architecture line 56-66 (`mark_worker_ready — AFTER`)
- **Flaw:** Phase 03 closes Critical-8 by collapsing the RMW into one `UPDATE … json_set(...)`. This handles concurrent same-kind `mark_worker_ready` calls, but the racy interleave with `set_current_model` (which **resets** `model_ready_at_per_worker = '{}'` per `core/model_state_store.py:72`) is unchanged. Plan never addresses it; "Acceptance" claims Critical-8 closed.
- **Failure scenario:** Admin swaps model via `/models/change`. set_current_model fires `INSERT ... ON CONFLICT DO UPDATE SET model_ready_at_per_worker='{}'` — clears readiness. Worker N (slow swap) finishes loading the *previous* model, calls `mark_worker_ready(idx=N, ready_at=t-1)` after the reset. json_set merges the stale entry into the freshly cleared map. Endpoint reports "1/4 ready" — but it's worker N's stale flag against the wrong model. UI users get told a model is partially online when no worker has actually loaded it.
- **Evidence:**
  - `core/model_state_store.py:60-76` — `set_current_model` overwrites `model_ready_at_per_worker` with `'{}'` unconditionally
  - `core/model_state_store.py:108-131` — `mark_worker_ready` has no causality check against `value`/`signal_at`
  - Phase 03 Step 3 test "test_two_workers_marking_ready_concurrently_both_persist" — does not include a concurrent `set_current_model` call
- **Suggested fix:** Either (a) include `signal_at` in the readiness map values (`{worker_idx: {ready_at, for_signal_at}}`) and discard reads where `for_signal_at < model_state.signal_at`; or (b) make `mark_worker_ready` check the current `signal_at` inside the same UPDATE and no-op if it doesn't match the worker's loaded version. Add a regression test that interleaves set_current_model with mark_worker_ready to actually exercise the race, otherwise Critical-8 remains open at the next audit.

---

## Cross-cutting: Verified plan claims (positive — no finding, recorded for adjudication)

- "seq column already exists, just populated as 0" — VERIFIED. `core/shared_store.py:54` declares `seq INTEGER NOT NULL DEFAULT 0`. `core/conversation_memory.py:73-83` inserts seq=0. No schema migration needed.
- "`_write_text_atomic` from Sprint 1 Phase 2" — VERIFIED in Sprint 1 plan (`phase-02-...md:132-148`) but **not yet on disk** (`grep` for `_write_text_atomic` in `core/` returns no matches; it lives only in plans). Phase 03 line 168-169 acknowledges this with "if not already extracted" — accept, but flag that Phase 03 implementation has a strict ordering dependency on Sprint 1 Phase 2 landing first.
- "FK CASCADE on conversation_messages" — VERIFIED. `core/shared_store.py:55-56` declares `FOREIGN KEY (session_id) REFERENCES conversation_sessions(session_id) ON DELETE CASCADE`. Phase 03's reliance on cascade is correct provided `PRAGMA foreign_keys=ON` is set on the cleanup connection — and it is via `_set_pragmas`/`open_durable_connection` (`core/shared_store.py:118-123`). OK.
- SQLite version (claim: ≥3.38 for `json_set`) — VERIFIED. Local `sqlite3.sqlite_version == '3.42.0'`. json_set works on numeric-string keys (verified by hand: `SELECT json_set('{}', '$.' || '0', 99)` → `'{"0":99}'`).
- "Sprint 1 already locked add_exchange legacy mode" — VERIFIED via `plans/260521-1530-sprint1-critical-fixes/phase-03-...md:1-78`. Sprint 2 dedup is correct.

---

## Unresolved questions for the planner

1. Has product owner accepted "1.05s of analytics retry then drop" as the data-loss budget for Critical-5? The plan flips a switch (silent loss → smaller silent loss) without an explicit owner sign-off. (Finding 4)
2. Is multi-worker uvicorn actually a future state, or is the "module promises it" framing aspirational? Phase 03/04's IMMEDIATE-vs-DEFERRED race only bites multi-worker; if single-worker is locked-in, the test cost is wasted; if multi-worker is real, the plan does not test it correctly. (Finding 3)
3. Should `time.time_ns()` be dropped entirely from Phase 04 Step 9, or paired with a real schema migration? Plan currently sits in the worst middle ground. (Finding 2)
4. Is the AST test in Phase 01 Step 2 expected to be the long-term regression guard for Critical-10, or a one-shot? If long-term, BLOCKING_FUNCS maintenance must be owned somewhere — current plan assigns it to "PR reviewer". (Finding 5)

---

## Status block

**Status:** DONE_WITH_CONCERNS
**Summary:** 8 findings — 2 Critical (deque slice-delete + time_ns/REAL precision) will fail at first execution; 4 High (transaction isolation, retry-then-drop framing, audit incompleteness + threadpool, test-count gate); 2 Medium (throttle TOCTOU, set_current_model reset race). Plan needs revision before `/ck:cook`.
**Concerns/Blockers:** Findings 1 and 2 are blocking — the plan's prescribed code does not run. Finding 3 is blocking for the multi-worker correctness claim Sprint 2 makes. Finding 4 may need product-owner conversation.
