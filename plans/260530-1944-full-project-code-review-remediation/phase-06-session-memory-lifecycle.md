---
phase: 06
title: "Session memory lifecycle"
status: complete
priority: P2
effort: 3-4h
dependencies: []
---

# Phase 06 — Session memory lifecycle

Finding: **H4 (HIGH)**.

## Overview
`SessionKBStore` grows unbounded: `cleanup_expired()` exists (`core/session_kb_state.py:148`) but nothing in production calls it (grep-verified: test-only caller), and there is no max-cap. Every session holds a float32 query-centroid embedding (~768 floats ≈ 3KB) until process restart → slow leak over uptime.

**Decision (user 2026-05-30 + scope-critic F1): CUT the background sweeper thread.** The original plan proposed a daemon/asyncio sweeper + `app_factory` startup wiring + shutdown-cancellation. For a ~3KB/session leak on a LAN tool (tens of concurrent users), that machinery (startup hook + thread lifecycle + cancellation-on-shutdown, which the plan itself flagged as a test-hang risk) is over-engineering. KISS replacement: **opportunistic expiry-on-insert + MAX_SESSIONS LRU cap**, both on the insert path that the cap must touch anyway. No new thread, no startup hook, no shutdown cancellation, no test-hang risk. Expose `sweep_once()` for tests + optional manual admin trigger.

## Requirements
- On insert, opportunistically run expiry (drop entries past TTL) — no external scheduler.
- Hard `MAX_SESSIONS` cap with LRU eviction when exceeded.
- **LRU must respect read-recency (red-team F8):** `last_updated` is currently bumped only in `update()` (`:107`); `get()` (`:77`) and `should_inherit()` (`:122`) read WITHOUT refreshing it. A conversation kept alive via inherited-lock reads (pronoun follow-ups) would otherwise be evicted as "least-recently-updated" mid-conversation → lost KB lock. Fix: touch `last_updated` on read paths that indicate the session is still active (at minimum when `should_inherit` returns the locked KB), OR have eviction key on a separate `last_accessed` timestamp bumped on every read+write.
- Thread-safe: reuse the store's existing `self._lock` (RLock, `:75`) — all paths already guarded, so no new race.
- NO background thread, NO `app_factory` changes.

## Architecture
Data flow: each `/ask` session → `lock()`/`get`/`should_inherit` touches a `state` keyed by `session_id` carrying `query_centroid` (float32). Fix: (1) at the start of the insert/lock path, opportunistically call the expiry sweep (cheap; bounded by store size); (2) after insert, if `len(self._sessions) > MAX_SESSIONS`, evict the least-recently-ACCESSED entries; (3) bump the recency timestamp on active read paths so a live conversation is not evicted. All under the existing `self._lock`.

## Related Code Files
**Modify:**
- `core/session_kb_state.py` — add `MAX_SESSIONS` cap + LRU eviction (keyed on access-recency) in the insert path; add opportunistic expiry-on-insert; bump recency on active read paths (`get`/`should_inherit`); expose `sweep_once()`.
**Do NOT modify:**
- `core/app_factory.py` — NO background sweeper wiring (cut).
**Read for context:**
- `core/session_kb_state.py:75` (`self._lock` RLock), `:77` (`get`), `:107` (`update` bumps `last_updated`), `:122` (`should_inherit`), `:144-156` (`unlock`, `cleanup_expired`), `:159-169` (singleton accessors).
**Create:**
- `tests/test_session_kb_store_lifecycle.py`

## Implementation Steps
1. **(TDD first)** Write `tests/test_session_kb_store_lifecycle.py`:
   - `test_expired_sessions_swept_on_insert` — insert with short TTL, advance/patch `time.monotonic`, do another insert, assert expired entry gone (no manual sweep call needed).
   - `test_sweep_once_clears_expired` — `sweep_once()` removes past-TTL entries (test/admin hook).
   - `test_store_caps_at_max_sessions` — insert `MAX_SESSIONS + k`, assert `len <= MAX_SESSIONS` and the least-recently-ACCESSED entries evicted.
   - `test_active_session_survives_eviction_pressure` — keep one session "warm" via `should_inherit`/`get` reads while inserting past the cap; assert the warm session is NOT evicted (guards F8 read-recency).
   - `test_eviction_is_thread_safe` — concurrent inserts beyond cap; assert no exception + bounded size.
   Run → fail.
2. Add `MAX_SESSIONS` cap + access-recency LRU eviction + expiry-on-insert; bump recency on active reads; add `sweep_once()`. NO thread, NO app_factory change.
3. Run `pytest tests/test_session_kb_store_lifecycle.py -v` → green; run session-related regression tests.

## Todo List
- [ ] Write failing lifecycle tests (incl. active-session-survives + thread-safety)
- [ ] Add MAX_SESSIONS cap + access-recency LRU eviction
- [ ] Add opportunistic expiry-on-insert
- [ ] Bump recency on active read paths (get/should_inherit) — fixes F8
- [ ] Expose sweep_once() (test/admin hook)
- [ ] Green tests + regression
- [ ] (NOT doing: background sweeper thread + app_factory wiring — cut)

## Success Criteria
- Expired entries are reclaimed on insert without any scheduler; store stays bounded; an actively-read session survives eviction pressure; no new thread/startup hook; full suite green.

## Risk Assessment
- **Likelihood Low / Impact Med:** if eviction keyed only on `last_updated` (write-time), a read-kept-alive conversation is wrongly evicted (F8). Mitigation: the `test_active_session_survives_eviction_pressure` test + bumping recency on active reads.
- **Likelihood Low / Impact Low:** opportunistic expiry on every insert adds a small per-insert cost (scan bounded by `MAX_SESSIONS`). Acceptable — insert is not a tight loop, and the scan is capped.
- Choose `MAX_SESSIONS` generously (>> realistic concurrent sessions on a LAN) so eviction is rare; document the value.
