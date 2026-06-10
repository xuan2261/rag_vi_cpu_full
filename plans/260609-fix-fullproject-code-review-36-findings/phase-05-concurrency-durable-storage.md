# Phase 05 — Concurrency / Durable Storage

## Context Links
- `core/analytics_store.py:129-167` (flush drains by count via popleft after snapshot)
- `core/conversation_memory.py:235-259` (SELECT-then-INSERT check-then-act race)
- `index_and_run.py:17-25` (multi-worker guard checks only WEB_CONCURRENCY env)
- `core/sse_concurrency.py` (global-only SSE slot cap, no per-session fairness)

## Overview
- Priority: P1 (Important + Minor)
- Status: pending
- Four concurrency defects across telemetry, session creation, worker safety, and SSE fairness.

## Key Insights
- `flush()` snapshots `pending=list(self._buffer)` under `_lock`, writes to SQLite OUTSIDE the lock, then on success
  `popleft`s `len(pending)` items under `_lock` again — events appended during the write get popped (silent loss).
  Fix = drain by identity (clear exactly the snapshotted items), not by count.
- `get_or_create_session` does SELECT (`:237`) then conditional INSERT (`:243`) → two concurrent first-touches of the
  same `session_id` race to INSERT → `IntegrityError` → 500.
- Multi-worker guard only inspects `WEB_CONCURRENCY`; `uvicorn --workers N` sets no such env, bypassing the guard.
- SSE cap is a single global counter; one session can exhaust all slots (no per-session fairness).

## Requirements
- Telemetry: events recorded during a flush are not lost; overflow drops are counted.
- Session: concurrent same-`session_id` creation does not 500.
- Worker: launching with >1 worker is detected and rejected regardless of mechanism.
- SSE: a single session cannot consume all global slots (per-session sub-cap), with global cap retained.

## Related Code Files
- Modify: `core/analytics_store.py` (snapshot-and-clear identical items under `_lock`)
- Modify: `core/conversation_memory.py` (`INSERT ... ON CONFLICT(session_id) DO UPDATE`)
- Modify: `index_and_run.py` (detect actual worker count / add positive launch marker)
- Modify: `core/sse_concurrency.py` (per-session cap + global cap)
- Create: `tests/test_analytics_flush_no_loss_under_concurrent_record.py`
- Create: `tests/test_session_create_concurrent_no_integrity_error.py`
- Create: `tests/test_multiworker_launch_guard_rejects.py`
- Create: `tests/test_sse_per_session_cap_fairness.py`

## Implementation Steps
1. RED — `tests/test_analytics_flush_no_loss_under_concurrent_record.py`:
   `test_record_during_flush_not_dropped`: patch SQLite write with a barrier that records an extra event mid-write;
   assert post-flush buffer still contains the late event (count reconciles, no silent loss).
2. GREEN — change flush to remove exactly the snapshotted items: re-acquire `_lock`, `popleft` only while the leftmost
   item `is` a snapshotted one, or rebuild the deque excluding snapshotted identities. Preserve `_dropped_count` accounting.
3. RED — `tests/test_session_create_concurrent_no_integrity_error.py`:
   `test_concurrent_same_session_id_no_500`: spawn N threads calling `get_or_create_session(same_id)`; assert no exception
   and exactly one row.
4. GREEN — replace SELECT-then-INSERT with single `INSERT ... ON CONFLICT(session_id) DO UPDATE SET last_active=...`
   (or `open_durable_immediate`); read `created_at` back after upsert.
5. RED — `tests/test_multiworker_launch_guard_rejects.py`:
   `test_worker_count_above_one_rejected`: simulate the worker-count signal (env or app-creation hook) >1 → assert
   `SystemExit`/guard raised. Keep test self-contained (call the guard function directly, do not spawn uvicorn).
6. GREEN — extract guard into a callable that reads worker count from BOTH `WEB_CONCURRENCY` and an app-creation-time
   marker; invoke at app creation so `--workers N` is caught.
7. RED — `tests/test_sse_per_session_cap_fairness.py`:
   `test_single_session_cannot_exhaust_all_slots`: acquire per-session-cap+1 slots for one session → last acquire denied
   while a different session can still acquire.
8. GREEN — add per-session counter + cap alongside the global cap in `sse_concurrency`. DESIGN CHOICE (flag in Risk):
   implement per-session cap rather than just doc-updating.
9. Blast radius — `pytest tests/ -v`; watch `test_*sse*`, `test_*conversation*`, `test_*analytics*`.

## Todo List
- [ ] Analytics drain-by-identity failing test → fix
- [ ] Session upsert failing test → ON CONFLICT
- [ ] Worker-guard failing test → detect actual worker count
- [ ] SSE per-session cap failing test → implement sub-cap
- [ ] Full suite green

## Success Criteria
- All four new test files pass; no telemetry loss, no session 500s, worker guard catches `--workers`, SSE fairness enforced.

## Risk Assessment
- Med (design): SSE per-session cap is a new behavior, not just a doc fix — could reject legitimate parallel streams for one session; pick a sane sub-cap and document.
- Med: ON CONFLICT requires a UNIQUE/PK on `session_id`; verify schema before relying on it, else add the constraint via the durable store's init.
- Low: analytics drain change is internal to flush.

## Security Considerations
- SSE per-session cap also limits per-session resource exhaustion (DoS hardening).

## Next Steps
- Independent; can parallelize with Phase 07.
