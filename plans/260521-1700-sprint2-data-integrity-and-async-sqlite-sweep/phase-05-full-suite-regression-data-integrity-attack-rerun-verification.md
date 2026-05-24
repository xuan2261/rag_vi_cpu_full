# Sprint 2 Phase 05 — Full-Suite Regression + Data-Integrity Attack Rerun + Verification Gate

**Created:** 2026-05-21
**Status:** pending
**Priority:** Sprint 2 gate
**Depends on:** Phases 01-04 of Sprint 2

## Context Links

- Sprint 2 overview: `sprint2-data-integrity-async-sqlite-tdd-overview.md`
- Sprint 1 Phase 06 verification — same gate pattern, this phase is its Sprint 2 counterpart

## Overview

Sprint 2 closed 5 Critical + 1 Medium across persistence/concurrency. Phase 05 proves:
1. All phase tests pass together
2. Existing test suite (Sprint 1 + base) still passes
3. Async event-loop responsive under concurrent stores
4. No data loss under simulated SQLite contention
5. Full diff review

## Requirements

- All Phase 01-04 unit tests pass (≥35 new tests across phases — was ≥25; red-team additions: M1 wiring, C3 maxlen, H4 shutdown+recovery, H1 admin-gating, C4 atomic_write extraction, C2 open_durable_immediate, M2 signal_at, H2 throttle race, C2 UNIQUE constraint)
- Existing pytest suite passes — **gate uses delta, not absolute number** *(red-team H6)*: `current_count_at_phase05_step1 + sprint2_new ≥ current_count_at_phase05_step1 + 35`. Pre-Sprint-2 collection captured in Step 1 below.
- 4 attack/stress scenarios reproduced + blocked
- Code-review subagent: 0 Critical accept on diff
- p95 `/ask` latency comparison uses **committed baseline file** with env fingerprint *(red-team H7)*; gate skipped if env mismatch beyond tolerance

> **Red Team H6 applied:** original gate `≥573 = 548 base + Sprint 1 + Sprint 2` contradicts Sprint 1's own ≥582 floor. Gate replaced with delta-based assertion measured at Phase 05 Step 1.

> **Red Team H7 applied:** "+5% baseline" was a vibe with no committed reference. Step 9 now requires a committed `tests/perf/baseline.json` with env fingerprint and an environment-stability gate.

## Architecture

```
Sprint 2 verification
│
├─ Layer 1 — Unit
│   pytest tests/ -v
│
├─ Layer 2 — Stress
│   tests/smoke/test_sprint2_concurrent_store_stress_smoke.py
│   tests/smoke/test_sprint2_event_loop_under_store_load_smoke.py
│
├─ Layer 3 — Attack rerun
│   tests/attacks/test_sprint2_analytics_lock_does_not_lose_events.py
│   tests/attacks/test_sprint2_cleanup_boundary_no_message_loss.py
│   tests/attacks/test_sprint2_concurrent_workers_all_marked_ready.py
│   tests/attacks/test_sprint2_perf_tracker_concurrent_no_corruption.py
│
├─ Layer 4 — Performance
│   compare baseline vs current
│
└─ Layer 5 — Diff review
    code-reviewer subagent on Sprint 2 diff
```

## Related Code Files

**Create:**
- `tests/smoke/test_sprint2_concurrent_store_stress_smoke.py`
- `tests/smoke/test_sprint2_event_loop_under_store_load_smoke.py`
- `tests/attacks/test_sprint2_analytics_lock_does_not_lose_events.py`
- `tests/attacks/test_sprint2_cleanup_boundary_no_message_loss.py`
- `tests/attacks/test_sprint2_concurrent_workers_all_marked_ready.py`
- `tests/attacks/test_sprint2_perf_tracker_concurrent_no_corruption.py`
- `tests/perf/test_ask_p95_baseline.py`  *(red-team H7)*
- `tests/perf/baseline.json`  *(red-team H7 — committed reference with env fingerprint)*
- `plans/260521-1700-sprint2-data-integrity-and-async-sqlite-sweep/reports/sprint2-phase05-test-count-baseline.md`  *(red-team H6)*
- `plans/260521-1700-sprint2-data-integrity-and-async-sqlite-sweep/reports/sprint2-completion-summary-and-sprint3-handoff.md`

## Implementation Steps

<!-- Updated: Validation Session 1 - new Step 0 generates perf baseline before Step 1+ work per Q2 -->
### Step 0 — Generate `tests/perf/baseline.json` with env fingerprint  *(red-team H7, validation Q2)*

> **Why this step exists:** Validation Session 1 confirmed the perf gate must remain authoritative. Grep-verified: `tests/perf/baseline.json` does not exist today (Sprint 1 didn't produce one). This step generates it BEFORE any other Phase 05 work so Step 10 (perf comparison) has a real reference.

1. Create `tests/perf/` directory and `tests/perf/test_ask_p95_baseline.py` skeleton (test logic finalized in Step 10).
2. Run a baseline measurement script:
   - Warm up the server with N requests against a fixed query set
   - Measure `p50, p95, p99` over a stable window (e.g. 200 requests post-warmup)
   - Compute `env_hash = sha256(f"{cpu_count}|{sqlite_version}|{python_version}|{platform}")` truncated to 12 hex chars
   - Write `tests/perf/baseline.json` with `{p50, p95, p99, env_hash, captured_at, captured_against_commit}`
3. Commit `tests/perf/baseline.json` as the authoritative reference. Subsequent Sprint 2 work compares against this file.
4. Document the capture procedure in `tests/perf/README.md` so Sprint 3+ can refresh the baseline reproducibly.
5. **Gate:** Step 1 below (and all later steps) MUST NOT proceed until `tests/perf/baseline.json` is committed.

### Step 1 — Pre-merge environment check + capture baseline test count  *(red-team H6)*
1. `git status` clean; only Sprint 2 changes
2. Confirm no unintended changes to Sprint 1 files
3. **Capture pre-Sprint-2 test count** by running `pytest --collect-only -q | tail -1` against the Sprint 1 tip and record value as `BASELINE_TEST_COUNT` in `reports/sprint2-phase05-test-count-baseline.md`. This number — measured, not assumed — drives the gate in Step 2.

### Step 2 — Full pytest with delta-based gate
1. `pytest tests/ -v --tb=short -x`
2. Expected: `pytest --collect-only` count ≥ `BASELINE_TEST_COUNT + 35` (from Step 1, with 35 = sum of new tests across Phase 01-04 after red-team accept)
3. All collected tests pass

### Step 3 — Stress smoke 1: concurrent store stress
1. `test_sprint2_concurrent_store_stress_smoke.py`:
   - 30 async tasks each calling endpoints that mutate stores
   - Run 10s
   - Assert: 0 RuntimeError, 0 data corruption (final reads consistent)

### Step 4 — Stress smoke 2: event-loop under store load
1. `test_sprint2_event_loop_under_store_load_smoke.py`:
   - 30 concurrent `/embedding/migrate/status`-like store-write tasks
   - Concurrent `/api/v1/health/live` polling
   - Assert: probe p95 < 100ms (proves Phase 01 to_thread wrapping + dedicated `SQLITE_IO_EXECUTOR`)

### Step 5 — Attack 1: analytics lock simulation
1. `test_sprint2_analytics_lock_does_not_lose_events.py`:
   - Lock analytics DB externally (simulate via patching `executemany`)
   - Generate 100 events
   - Wait retry window
   - Unlock
   - Assert: 100 events ultimately persisted (with retry logs); `dropped_count == 0`
   - Additional: send SIGTERM mid-retry → `analytics_buffer.unflushed.jsonl` exists; restart → events replayed

### Step 6 — Attack 2: cleanup boundary (multi-process)
1. `test_sprint2_cleanup_boundary_no_message_loss.py`:
   - Stress: 50 sessions hit by cleanup right at expiration boundary while user appends messages from a separate process
   - Assert: no user message lost (count by session_id matches sent count)

### Step 7 — Attack 3: concurrent worker readiness (multi-process + signal_at)
1. `test_sprint2_concurrent_workers_all_marked_ready.py`:
   - Simulate 4 workers (separate processes) each `mark_worker_ready(idx, ready_at)` simultaneously
   - Assert: final readiness map has 4 entries; no overwrites
   - Additional: interleave `set_current_model` (signal_at bump) with slow `mark_worker_ready` from a stale cycle → readers correctly discard the stale entry

### Step 8 — Attack 4: perf tracker corruption + throttle race
1. `test_sprint2_perf_tracker_concurrent_no_corruption.py`:
   - 8 threads × 200 metrics each + concurrent saves
   - Final JSON parses cleanly; metric counts sum correctly
2. Additional: 4-thread throttle race produces ≤5 file writes in 5 seconds (red-team H2)

### Step 9 — Performance baseline comparison via committed file  *(red-team H7)*
1. `tests/perf/test_ask_p95_baseline.py`:
   - Runs N warm requests against the same query set in a sandboxed env
   - Reads `tests/perf/baseline.json` for prior `{p50, p95, p99, env_hash}`
   - Computes current run's `env_hash` from `(cpu_count, sqlite_version, python_version, platform)`
   - If env_hash mismatches the baseline by more than tolerance: skip the gate with a clear `pytest.skip` reason and log to report
   - If env matches: assert current p95 ≤ baseline p95 × 1.05
2. Commit `tests/perf/baseline.json` with the post-Sprint-1 measured values BEFORE Sprint 2 work begins (so the file is authoritative). If Sprint 1 didn't produce one, this Step blocks until Sprint 1 baseline is generated.
3. Document in `reports/sprint2-performance-comparison-vs-sprint1-baseline.md` with the env_hash and skip-or-pass status.
4. Assert: no metric > +5% **on matched env**; on mismatched env document the regression-or-skip and require manual sign-off in the report.

### Step 10 — Diff review
1. Spawn code-reviewer subagent with Sprint 2 diff (Stages 1+2+3)
2. Adjudicate; Critical Accept → BLOCK and loop back
3. Document in `reports/sprint2-code-review-stage1-stage2-stage3-adjudicated.md`

### Step 11 — Final acceptance
1. All layers green; mark phases completed via `ck plan check`
2. Generate completion summary (closed findings + lessons + Sprint 3 handoff)

## Todo List

- [ ] **Step 0:** `tests/perf/baseline.json` generated and committed with env fingerprint BEFORE any other Phase 05 work *(red-team H7, validation Q2)*
- [ ] Pre-merge env check + `BASELINE_TEST_COUNT` captured *(red-team H6)*
- [ ] Full pytest passes (delta gate: `≥ BASELINE_TEST_COUNT + 35`)
- [ ] Stress smoke 1, 2 pass
- [ ] Attack 1 pass — analytics lock + SIGTERM-mid-retry + recovery
- [ ] Attack 2 pass — cleanup boundary multi-process
- [ ] Attack 3 pass — concurrent workers all marked + signal_at causality interleave
- [ ] Attack 4 pass — perf tracker concurrent + 4-thread throttle race
- [ ] **Performance baseline file `tests/perf/baseline.json` committed with env fingerprint** *(red-team H7)*
- [ ] Performance comparison documented (delta ≤ +5% on matched env, or skip with sign-off on mismatch)
- [ ] Diff review zero Critical accept
- [ ] Phases marked completed
- [ ] Completion summary written
- [ ] Sprint 3 handoff doc references unblocked plan

## Success Criteria

- All 11 steps green
- Sprint 2 PR ready: title `Sprint 2 — close 5 Critical data-integrity findings`, body links to overview + each phase
- Sprint 3 unblocked

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Threadpool exhaustion under stress | Medium | High | **Dedicated `SQLITE_IO_EXECUTOR(max_workers=16)`** added in Phase 01 isolates SQLite I/O from FastAPI's default pool *(red-team H3)* |
| SQLite version too old for json_set | Low | Medium | Phase 03 has hardened fallback path (using `open_durable_immediate()`, NOT `with conn:`) |
| Performance regression > 5% | Low | Medium | Profile + tune; baseline file with env fingerprint enables reproducible gate *(red-team H7)* |
| Test-count gate admits regressions | n/a | n/a | Delta-based gate measured at Step 1, not absolute number *(red-team H6)* |
| Multi-thread test passes despite race | n/a | n/a | Attack tests use `ProcessPoolExecutor` for true parallelism, not threads *(red-team C2)* |

## Security Considerations

- No new attack surface
- `analytics_dropped_events_total` is admin-gated from Phase 02 *(red-team H1)* — Sprint 3 auth gates do not need to retroactively cover this counter

## Next Steps

- Sprint 3 unblocked: auth gates + Pydantic + prompt-delimiter
- Sprint 4 still blocked on Sprint 1 Phase 4 (already complete) — can run parallel to Sprint 3
