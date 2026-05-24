---
name: sprint2-data-integrity-async-sqlite-tdd-overview
description: Sprint 2 overview — 5 Critical persistence/concurrency fixes + B-M-5 (async sweep, atomic flush, atomic transactions, SQLite-mode ordering)
metadata:
  type: project
  status: pending
  priority: Sprint 2 (Critical, data integrity)
  blockedBy: [project:260521-1530-sprint1-critical-fixes]
  blocks: [project:260521-1730-sprint3-auth-and-validation-and-prompt-delimiter-hardening]
---

# Sprint 2 — Data Integrity & Async Sweep

**Created:** 2026-05-21
**Methodology:** TDD (`--deep --tdd`)
**Source:** Code-review findings Critical 5, 6, 8, 9, 10 + Medium B-M-5
**Working dir:** `C:\Work\rag_vi_cpu_full`
**blockedBy:** `[260521-1530-sprint1-critical-fixes]`
**blocks:** `[260521-1730-sprint3-auth-and-validation-and-prompt-delimiter-hardening]`

## Goal

Close 5 Critical persistence/concurrency findings + 1 Medium correctness issue. After Sprint 2, the service:
- Does not block the FastAPI event loop on SQLite writes (no p95 latency spikes)
- Does not lose telemetry events on flush failure
- Cannot delete live conversation sessions during cleanup
- Does not lose multi-worker readiness markers under race
- Does not corrupt `model_performance_tracker` JSON under concurrent metric writes
- Has correct ordering guarantees in SQLite-mode conversation memory (no interleave on Windows 15ms clock)

## Verified context (carries forward from Sprint 1)

- Production = single-worker uvicorn → some Critical (8) reduced impact, but multi-worker correctness still required (module promises it)
- Conversation memory = legacy in-memory thuần in prod; SQLite mode tested but not default → ordering verification keeps SQLite-mode shippable
- Sprint 1 added `try_acquire_rate_limit` callsites + atomic `app_config.json` write — Sprint 2 follows the same atomic-write + lock-through-write patterns

## Deduplicated against Sprint 1

User asked Sprint 2 to include "lock add_exchange legacy". This is **already done in Sprint 1 Phase 3** (Critical-15). Sprint 2 retains only the **"verify SQLite-mode seq ordering"** half — the separate concern.

## Phases

| # | File | Status | Closes | Blocks |
|---|------|--------|--------|--------|
| 01 | [phase-01-async-sweep-wrap-blocking-sqlite-and-io-in-routes.md](phase-01-async-sweep-wrap-blocking-sqlite-and-io-in-routes.md) | pending | Critical-10 | — |
| 02 | [phase-02-analytics-store-flush-atomicity-no-event-loss-on-error.md](phase-02-analytics-store-flush-atomicity-no-event-loss-on-error.md) | pending | Critical-5 (after wiring `AnalyticsBuffer` into prod path) | — |
| 03 | [phase-03-cleanup-and-state-store-and-perf-tracker-atomic-transactions.md](phase-03-cleanup-and-state-store-and-perf-tracker-atomic-transactions.md) | pending | Critical-6, 8, 9 | 02, 04 (Step 0a/0b prerequisites) |
| 04 | [phase-04-conversation-memory-sqlite-mode-seq-ordering-monotonic.md](phase-04-conversation-memory-sqlite-mode-seq-ordering-monotonic.md) | pending | B-M-5 | — |
| 05 | [phase-05-full-suite-regression-data-integrity-attack-rerun-verification.md](phase-05-full-suite-regression-data-integrity-attack-rerun-verification.md) | pending | regression | 01-04 |

**Phase 03 Step 0a (`core/atomic_write.py` extraction) and Step 0b (`open_durable_immediate()`) are hard prerequisites for Phases 02 and 04** — red-team C4 and C2 confirmed neither helper exists yet. Validation Session 1 Q3 chose **inline-at-each-phase**: Phases 02 and 04 each declare a Step 0.0 helper-adoption preface that imports the helpers if Phase 03 has merged, otherwise inlines the extraction (idempotent — second author's PR lands as no-op).

Phases 01, 02, 04 can run in parallel **after** Phase 03 Step 0a + 0b land. Phase 05 is the gate.

## Out of scope (Sprint 3+)

- Auth gates on session endpoints, Pydantic schemas, prompt-delimiter — Sprint 3
- KB-routing calibration / tiebreak / PII — Sprint 4
- Migrating `conversation_messages.timestamp` from REAL → INTEGER (would enable nanosecond precision; out of scope for Sprint 2 — see Phase 04 red-team C5 note)
- Removing the `routes/analytics.py` in-memory list dual-write once dashboards switch to durable backend (Sprint 3 follow-up — see Phase 02 Step 0.1; validation Q4 confirmed dual-write retained for Sprint 2)

## Acceptance for Sprint 2

- 5 Critical findings have a passing regression test (Critical-5 only counts as closed AFTER Phase 02 Step 0.1 wiring lands)
- 1 Medium B-M-5 has a passing ordering test
- Existing tests + Sprint 2 new tests pass — gate uses **delta** captured at Phase 05 Step 1 (`current ≥ baseline + 35`), NOT an absolute count *(red-team H6)*
- Hand-run attack reruns: insert-fail simulation, cleanup-during-update, concurrent metric writes all return safe behaviour
- p95 `/ask` latency under concurrent SQLite writes within +5% of Sprint 1 baseline **measured against committed `tests/perf/baseline.json` with env fingerprint** *(red-team H7)*

## Red Team Review

### Session — 2026-05-21
**Reviewers:** Security Adversary, Failure Mode Analyst, Assumption Destroyer (3 reviewers, 5 phases)
**Findings:** 15 (15 accepted, 0 rejected)
**Severity breakdown:** 6 Critical, 7 High, 2 Medium

| # | Finding | Severity | Disposition | Applied To |
|---|---------|----------|-------------|------------|
| C1 | `del deque[:N]` is TypeError — slice not supported on `collections.deque` | Critical | Accept | Phase 02 (Architecture, Steps 2/6, popleft loop) |
| C2 | `with conn:` is DEFERRED, not BEGIN IMMEDIATE — RMW races survive | Critical | Accept | Phase 03 (Step 0b adds `open_durable_immediate()`); Phase 04 (`open_durable_immediate()` + UNIQUE(session_id, seq)) |
| C3 | Analytics retry loop is DoS amplifier; deque has no `maxlen` | Critical | Accept | Phase 02 (`deque(maxlen=10000)` + overflow counter + 1/min WARN throttle) |
| C4 | `_write_text_atomic` referenced but never extracted — Sprint 1 declined | Critical | Accept | Phase 03 Step 0a extracts to `core/atomic_write.py` with regression test |
| C5 | `time.time_ns()` stored in REAL column truncates ~3 digits | Critical | Accept | Phase 04 Step 9 dropped — seq is authoritative |
| C6 | AST blocking-call check has both false negatives + false positives | Critical | Accept | Phase 01 Step 2 rewritten as parent-aware module-resolution check; hallucinated `_record_query_log` removed |
| H1 | `analytics_dropped_events_total` exposed unauthenticated — DoS oracle | High | Accept | Phase 02 (admin-gated `/api/v1/analytics/stats`; `/overview` does not expose) |
| H2 | Throttle `_last_save_at` RMW outside lock — TOCTOU defeats throttle | High | Accept | Phase 03 (CAS inside `self.lock` + 4-thread race test) |
| H3 | ThreadPoolExecutor sizing wrong; Phase 01 audit table incomplete | High | Accept | Phase 01 (dedicated `SQLITE_IO_EXECUTOR(max_workers=16)`; audit table placeholder removed) |
| H4 | Retry `time.sleep` blocks shutdown drain; events lost without log | High | Accept | Phase 02 (`_stop.wait` instead of `time.sleep`; bounded shutdown drain; persist `unflushed.jsonl` for next-start replay) |
| H5 | Retry-then-drop is silent loss = same class as Critical-5 | High | Accept (modified) | Phase 02 Step 0.5 — product-owner sign-off in `reports/sprint2-phase02-retry-budget-product-owner-signoff.md`; alarming threshold; `_pending_failed` table reserved as fallback |
| H6 | Test-count gate `≥573` contradicts Sprint 1's ≥582 | High | Accept | Phase 05 Step 1 captures `BASELINE_TEST_COUNT` empirically; gate uses delta `+35` |
| H7 | "+5% baseline" is undefined / non-reproducible | High | Accept | Phase 05 Step 9 + committed `tests/perf/baseline.json` with env fingerprint; skip-on-mismatch |
| M1 | Phase 02 fixes target unused `AnalyticsBuffer` — Critical-5 not closed | Medium | Accept | Phase 02 Step 0.1 wires `AnalyticsBuffer` into `routes/analytics.py.record_query` (dual-write); acceptance for Critical-5 gated on this step |
| M2 | `mark_worker_ready` race with `set_current_model` not closed | Medium | Accept | Phase 03 (signal_at-tagged readiness entries; reader filter; Step 4.5 interleave test) |

### Whole-Plan Consistency Sweep

After applying all 15 findings, re-read every plan file and reconciled:
- Overview phase table updated to reflect Phase 03 Step 0a/0b prerequisite ordering for Phases 02 and 04
- Scope-out list updated: nanosecond-timestamp migration deferred (red-team C5); analytics dual-write retirement deferred to Sprint 3 (red-team M1)
- Acceptance criteria updated: Critical-5 closure conditional on Phase 02 Step 0.1 wiring; test-count gate switched to delta; perf gate references committed baseline file
- Risk register entries updated across phases to mark resolved items as `n/a | n/a` rather than fabricated mitigations
- Removed Phase 04 Step 9 (`time.time_ns()` upgrade) wherever it was referenced
- Removed claims of "BEGIN IMMEDIATE via `with conn:`" — every transactional write in Phases 03 and 04 now references `open_durable_immediate()`
- Replaced `del self._buffer[:N]` references with `popleft()` loop pattern in Phase 02
- Hallucinated `_record_query_log` removed from Phase 01 BLOCKING_FUNCS

No unresolved contradictions remain. Plan is consistent and ready for `/ck:cook` when the user gives approval.

## Validation Log

### Session 1 — 2026-05-21
**Trigger:** `/ck:plan validate plans\260521-1700-sprint2-data-integrity-and-async-sqlite-sweep\`
**Questions asked:** 4
**Verification spot-check (Step 2.5):** 7 claims — 6 VERIFIED, 0 FAILED, 1 self-flagged (perf baseline absent — already in plan).

#### Questions & Answers

1. **[Assumptions]** Phase 02 Step 0.5 retry-budget product-owner sign-off (red-team H5) — accept drop-with-counter or switch to durable `_pending_failed` table?
   - Options: 1 drop-with-counter + alarming (Recommended) | 2 `_pending_failed` SQLite table | 3 hybrid | 4 Other
   - **Answer:** 1 — accept drop-with-counter + alarming
   - **Rationale:** Matches Sprint 1's fail-loud pattern; avoids sub-phase. Sign-off in `reports/sprint2-phase02-retry-budget-product-owner-signoff.md` records this decision verbatim.

2. **[Risks]** Phase 05 Step 9 perf baseline file `tests/perf/baseline.json` (red-team H7) — file absent. When to generate?
   - Options: 1 Phase 05 Step 0 before any other Phase 05 work (Recommended) | 2 Skip perf gate Sprint 2 | 3 Opportunistic with skip-on-absent | 4 Other
   - **Answer:** 1 — generate in Phase 05 Step 0
   - **Rationale:** Keeps perf gate authoritative. New Step 0 added to Phase 05 (renumbering shifts existing Step 1+ → Step 2+).

3. **[Architecture]** Phase 03 Step 0a / 0b helper landings as prerequisite for Phases 02 and 04 — strict ordering, inline-at-each-phase, or extract Phase 00?
   - Options: 1 Strict ordering | 2 Inline at top of each phase (Recommended) | 3 Extract Phase 00 | 4 Other
   - **Answer:** 2 — inline at top of each phase
   - **Rationale:** Preserves parallel-execution promise (Phases 01, 02, 04 in flight simultaneously). Helper extraction is idempotent — second author lands no-op. Phase 02 + Phase 04 each declare a local "Step 0 — adopt helpers from Phase 03 Step 0a/0b (inline if not yet merged)" preface so neither phase blocks on Phase 03's PR ordering.

4. **[Scope]** M1 dual-write retirement (`routes/analytics.py` in-memory list `_analytics_store`) — keep through Sprint 2 or retire in Phase 02 Step 0?
   - Options: 1 Keep dual-write Sprint 2 (Recommended) | 2 Retire in-memory list now | 3 Deprecation warning + keep | 4 Other
   - **Answer:** 1 — keep dual-write through Sprint 2
   - **Rationale:** Narrows blast radius. `get_analytics_store()` consumers (`/api/analytics/overview`) keep current behavior. Retirement tracked as Sprint 3 follow-up (already noted in scope-out list).

#### Confirmed Decisions
- Phase 02 retry-budget sign-off: **drop-with-counter + alarming** (Q1)
- Phase 05 perf baseline: **generate in new Step 0** before any other Phase 05 work (Q2)
- Phase 03 Step 0a/0b: **inline-at-each-phase** preface for Phases 02 and 04 (Q3)
- M1 dual-write: **keep through Sprint 2**, retire in Sprint 3 (Q4)

#### Action Items
- [ ] Phase 02 — add explicit Step 0 preface: "adopt `core/atomic_write.py` and `open_durable_immediate()` from Phase 03 Step 0a/0b; if not yet merged, inline the helper extraction here (idempotent)"
- [ ] Phase 04 — same Step 0 preface
- [ ] Phase 05 — insert new Step 0 "Generate `tests/perf/baseline.json` with env fingerprint"; renumber existing Steps 1+ → 2+

#### Impact on Phases
- Phase 02: Architecture preface + Todo entry for inline helper-adoption fallback
- Phase 04: Architecture preface + Todo entry for inline helper-adoption fallback
- Phase 05: Step 0 added; Todo + Implementation Steps renumbered

### Session 1 — Whole-Plan Consistency Sweep

After propagation, re-read every plan file and reconciled:
- Overview phase table footnote tightened: phases 02 / 04 use "inline-or-import" preface; ordering not strictly serial.
- Phase 02 Step 0 (now "0.0 helper-adoption preface" before existing M1 wiring step, which becomes 0.1) — no contradiction with existing red-team M1 wording; both kept.
- Phase 04 Step 0 (helper-adoption preface) sits before existing Step 0 (schema migration), which becomes 0.1.
- Phase 05 Step 0 (baseline generation) is new; existing Step 1 (env check + test count) stays; perf comparison at original Step 9 (now Step 10) reads the baseline file written in Step 0.
- Acceptance criteria section in overview unchanged — still references committed `tests/perf/baseline.json`. Step 0 makes the commit happen during Sprint 2.
- Q4 confirms scope-out item already listed (analytics dual-write retirement → Sprint 3); no diff needed.
- "Step 0" prose-references in Phase 02 / Phase 04 / overview repointed to `Step 0.1` to match new numbering (Implementation Steps, Architecture diagram captions, Risk Assessment rows, Related Code Files notes).
- Overview Risk row M1 mitigation line updated to point at `Step 0.1`.
- Overview Risk row H5 mitigation re-worded: drop-with-counter chosen; `_pending_failed` table NOT pursued (no longer "fallback if rejected").
- Final scan confirmed all surviving `with conn:` / `_record_query_log` / `del self._buffer[:` / `time.time_ns()` mentions are inside narrative explicitly marking those patterns as rejected (NOT-clauses, "removed", "hallucinated"). No silent contradictions remain.

No unresolved contradictions remain. Plan is consistent and ready for `/ck:cook` when the user gives approval.
