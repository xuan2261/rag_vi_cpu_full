# Sprint 2 Phase 04 — Conversation Memory SQLite-Mode Seq Ordering Monotonic Per Session

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium-rising-Critical (correctness in shippable mode)
**Closes:** B-M-5 (SQLite mode collides timestamps on Windows 15ms clock; ordering relies on autoincrement id)
**TDD:** Yes

## Context Links

- Defect: `core/conversation_memory.py:74-90` — both rows of a turn inserted with same `time.time()` and `seq=0`. `get_context` orders by `(timestamp, id)`. Concurrent same-session writes can collide on timestamp on Windows; cross-request user/assistant pairs interleave on read.
- Sprint 1 Phase 03 already locked legacy mode. SQLite mode is the future-default — must ship with correct ordering.

> **Red Team C2 applied:** original architecture used `with conn:` claiming "BEGIN IMMEDIATE". `core/shared_store.py:143` opens connections with default `isolation_level=''` — that's deferred, not immediate. Two writers can both pass `SELECT max(seq)`, both get base=K, both INSERT (K, K+1). The schema has no `UNIQUE(session_id, seq)` constraint to surface the collision. This phase now uses the `open_durable_immediate()` helper added in Phase 03 Step 0b AND adds a `UNIQUE(session_id, seq)` constraint as defense-in-depth. Tests must run multi-process (not multi-thread) because the GIL serializes thread-only races on this code path.

> **Red Team C5 applied:** original Step 9 said "switch from `time.time()` to `time.time_ns()`; verify schema column is INTEGER large enough." Schema is REAL (`core/shared_store.py:53` — `timestamp REAL NOT NULL`). float64 mantissa is 53 bits; storing 1.78×10^18 ns truncates ~3 decimal digits. Step 9 is **dropped** — seq is authoritative, time_ns adds nothing useful and risks downstream consumers (analytics, debug exports, `get_history` line 300) reading garbage. If precise nanosecond timestamps are needed in a future sprint, that requires a real INTEGER column migration with `user_version` bump.

## Overview

When the deploy switches to SQLite mode (planned), conversation history ordering depends on autoincrement `id`. Concurrent same-session writes (browser retry, two tabs) can interleave: user1 → user2 → asst1 → asst2 inserted with same timestamp; later read by `(timestamp, id)` may show wrong pairing.

Fix: per-session monotonic `seq` integer assigned under SQLite advisory lock or via `INSERT...ON CONFLICT` + `MAX(seq)+1`.

## Key Insights

- The `seq` column already exists in schema (`core/shared_store.py:54` — verified) but is currently always `0`. Just populate it correctly.
- Per-session monotonic counter via SQL: `INSERT ... SELECT coalesce(max(seq)+1, 0) FROM conversation_messages WHERE session_id=?`
- This is atomic ONLY if wrapped in `open_durable_immediate()` (added in Phase 03 Step 0b). `with conn:` defaults to deferred and would NOT serialize concurrent same-session writers. *(red-team C2)*
- **Add `UNIQUE(session_id, seq)` constraint** as defense-in-depth so any race manifests as `IntegrityError` rather than silent duplicate. Schema has only `idx_messages_session_seq` (non-unique index) today. *(red-team C2)*
- Alternative: app-side counter (in-memory dict per session_id) with lock — fast but lost on restart. SQL approach is durable.
- Drop `time.time_ns()` change (red-team C5): `timestamp` column is REAL; ns precision is silently truncated by float64 mantissa. Seq is authoritative for ordering — time_ns adds risk without benefit.

## Requirements

### Functional
- Each insert into `conversation_messages` for a session gets `seq = (current_max_seq_for_session) + 1`
- Pair insert (user + assistant) gets consecutive seq values within a single transaction (`open_durable_immediate()`)
- `get_context` orders by `(seq, id)` and returns correct order even with same timestamp
- Concurrent writes for same session do NOT collide on seq — enforced by `UNIQUE(session_id, seq)`
- Inserts under multi-process load either succeed with distinct seq, or one writer retries on `IntegrityError` (not silent duplicate)

### Non-functional
- Insert latency overhead < 5ms (one extra SELECT MAX inside tx; covered by existing `idx_messages_session_seq`)
- Backward compat: existing rows with seq=0 remain readable (legacy ordering by id) — but `UNIQUE(session_id, seq)` migration must handle pre-existing duplicate seq=0 rows by re-numbering them or by making the constraint partial

## Architecture

```
schema migration — Step 0.1 (red-team C2 defense-in-depth)
─────────────────────────────────────────────────────────
-- Pre-flight: re-number any pre-existing seq=0 duplicates per session
-- (legacy rows where current code wrote seq=0 for every message)
WITH numbered AS (
    SELECT id, session_id,
           ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY id) - 1 AS new_seq
    FROM conversation_messages
)
UPDATE conversation_messages
   SET seq = (SELECT new_seq FROM numbered WHERE numbered.id = conversation_messages.id);

-- Then add the unique constraint (SQLite has no ALTER TABLE ADD CONSTRAINT;
-- create unique index instead — semantically equivalent)
CREATE UNIQUE INDEX IF NOT EXISTS uq_messages_session_seq
    ON conversation_messages(session_id, seq);

-- Bump user_version
PRAGMA user_version = N+1;


add_exchange — AFTER (red-team C2 applied)
──────────────────────────────────────────
from core.shared_store import open_durable_immediate

with open_durable_immediate() as conn:           # explicit BEGIN IMMEDIATE
    cur = conn.execute(
        "SELECT coalesce(max(seq), -1) FROM conversation_messages WHERE session_id = ?",
        (session_id,)
    )
    base = cur.fetchone()[0] + 1
    now = time.time()                             # keep float seconds; seq is authoritative
    try:
        conn.executemany(
            "INSERT INTO conversation_messages "
            "(session_id, role, content, timestamp, seq) VALUES (?, ?, ?, ?, ?)",
            [
                (session_id, "user", user_msg, now, base),
                (session_id, "assistant", assistant_msg, now, base + 1),
            ]
        )
    except sqlite3.IntegrityError as e:
        # UNIQUE(session_id, seq) tripped — another writer beat us despite IMMEDIATE
        # (should not happen, but defense-in-depth)
        rag_logger.error("CONV_MEMORY", f"seq collision for session {session_id}: {e}")
        raise

get_context
─────
SELECT role, content FROM conversation_messages
  WHERE session_id = ?
  ORDER BY seq ASC, id ASC
  LIMIT ?
```

## Related Code Files

**Modify:**
- `core/conversation_memory.py` SQLite-mode `add_exchange` and `get_context`
- `core/shared_store.py` schema definition (add `CREATE UNIQUE INDEX IF NOT EXISTS uq_messages_session_seq`)

**Migration:**
- One-shot SQL in startup path (or migration file) that re-numbers existing seq=0 duplicates per session before the unique index can be created — see Step 0.1 architecture diagram

**Tests (NEW):**
- `tests/test_conversation_memory_sqlite_seq_monotonic_per_session.py`
- `tests/test_conversation_memory_sqlite_pair_insert_consecutive_seq.py`
- `tests/test_conversation_memory_sqlite_concurrent_same_session_no_collision.py` *(multi-process, not multi-thread — red-team C2)*
- `tests/test_conversation_memory_sqlite_get_context_orders_by_seq.py`
- `tests/test_conversation_memory_sqlite_legacy_seq_zero_rows_renumbered.py`  *(red-team C2 migration)*
- `tests/test_conversation_memory_sqlite_unique_constraint_blocks_duplicate.py`  *(red-team C2 defense-in-depth)*

## Implementation Steps (TDD)

<!-- Updated: Validation Session 1 - inline helper-adoption preface added per Q3 -->
### Step 0.0 — Helper-adoption preface (inline-or-import from Phase 03 Step 0b)  *(validation Q3)*

> **Why this step exists:** Phase 04 imports `open_durable_immediate()` from `core/shared_store.py` (added by Phase 03 Step 0b). To preserve parallel execution, Phase 04 does NOT block on Phase 03's PR landing first.

1. `try: from core.shared_store import open_durable_immediate` — if ImportError, run Phase 03 Step 0b inline (add helper + `SQLITE_HAS_JSON_SET` startup probe + lock-holding regression test).
2. After inlining, re-run Phase 03 Step 0b's `test_shared_store_open_durable_immediate_holds_write_lock.py` to confirm IMMEDIATE acquisition.
3. If Phase 03's PR has already merged when Phase 04 lands, this step is a no-op import.

### Step 0.1 — Schema migration: re-number legacy seq=0 + add UNIQUE constraint  *(red-team C2)*

> Without this step, the new code path's UNIQUE constraint cannot be created (existing rows have seq=0 for every message → duplicate). And without the unique constraint, race conditions silently produce duplicate seq values that ORDER BY seq cannot disambiguate.

1. Failing test `test_legacy_seq_zero_rows_renumbered`:
   - Pre-insert 6 rows with seq=0 across 2 sessions
   - Run migration
   - Assert: per session, seq values are `[0, 1, 2]` ordered by id
   - Assert: `CREATE UNIQUE INDEX uq_messages_session_seq` exists
2. Implement migration in `core/shared_store.py` startup path (idempotent — only runs if `user_version < N+1`):
   - Run the `WITH numbered AS ... UPDATE` SQL
   - Then `CREATE UNIQUE INDEX IF NOT EXISTS uq_messages_session_seq ON conversation_messages(session_id, seq)`
   - Bump `PRAGMA user_version = N+1`
3. Run → MUST pass

### Step 1 — Failing test: monotonic seq per session
1. `test_seq_increments_monotonically_for_session`:
   - Insert 10 turns for session "A"
   - Read all rows → `seq` values are `[0, 1, 2, ..., 19]` (10 turns × 2 messages)
2. `test_different_sessions_independent_seq`:
   - Insert turns for A and B alternating
   - Each session's seq independent (both start at 0)
3. Run → MUST fail (current seq always 0)

### Step 2 — Implement SELECT MAX + insert via `open_durable_immediate()`
1. In `add_exchange` SQLite path, use `open_durable_immediate()` (NOT `with conn:`) — relies on Phase 03 Step 0b *(red-team C2)*
2. SELECT max(seq), compute base, executemany with explicit seq values
3. Run tests → MUST pass

### Step 3 — Failing test: pair insert consecutive
1. `test_pair_insert_user_and_assistant_seq_consecutive`:
   - Insert turn → user.seq=K, assistant.seq=K+1
   - No other rows insert between them (transaction)
2. Run → MUST pass after Step 2 (already in same tx)

### Step 4 — Failing test: concurrent same session (multi-PROCESS, not multi-thread)  *(red-team C2)*
1. `test_N_processes_same_session_no_seq_collision`:
   - Use `concurrent.futures.ProcessPoolExecutor(max_workers=10)` — threads alone serialize via GIL and would mask the race
   - Each process calls `add_exchange("S", f"u{i}", f"a{i}")` simultaneously
   - Read all rows → 20 unique seq values (no duplicates)
   - Each (user, assistant) pair has consecutive seq
2. Run → exposes race when `open_durable_immediate()` is missing or not used

### Step 5 — Verify `open_durable_immediate()` behavior
1. Phase 03 Step 0b adds `open_durable_immediate()` to `core/shared_store.py`. Confirm it actually issues `BEGIN IMMEDIATE` (Phase 03 Step 0b test covers this — Phase 04 reuses).
2. Test must pass under multi-process 50-iteration stress for 5s without collision

### Step 5.5 — Failing test: UNIQUE constraint catches any race leakage  *(red-team C2 defense-in-depth)*
1. `test_unique_constraint_blocks_duplicate_seq`:
   - Manually attempt to INSERT two rows with `(session_id="X", seq=5)` outside the `open_durable_immediate()` path
   - Assert `sqlite3.IntegrityError` raised
2. Verify the constraint is enforced (PRAGMA + EXPLAIN QUERY PLAN)

### Step 6 — Failing test: get_context orders by seq
1. `test_get_context_orders_by_seq_not_timestamp`:
   - Manually insert 4 rows with same `timestamp` but `seq` values `[3, 1, 0, 2]` (must be in different sessions OR after dropping unique index temporarily — choose 4 different session_ids to keep the constraint)
   - `get_context()` returns rows in order [seq=0, 1, 2, 3]
2. Run → MUST fail (current code orders by `(timestamp, id)`)

### Step 7 — Update get_context ORDER BY
1. Change to `ORDER BY seq ASC, id ASC`
2. Run test → MUST pass

### Step 8 — Failing test: legacy rows replayed correctly post-migration
1. `test_legacy_rows_renumbered_then_new_rows_continue_seq`:
   - Pre-migrate scenario: 4 rows with seq=0 → migration runs → seq values [0, 1, 2, 3]
   - Insert 2 new rows with `add_exchange` → seq values [4, 5]
   - `get_context()` returns 6 rows in correct order
2. Run → must pass after Step 0.1 migration

### ~~Step 9 — `time.time_ns()` for timestamp~~  *(removed by red-team C5)*

> Original Step 9 said "switch from `time.time()` to `time.time_ns()`; verify schema column is INTEGER large enough." Schema is REAL (`core/shared_store.py:53`) — float64 mantissa silently truncates ns precision. Seq is now authoritative. Step removed; if precise nanosecond timestamps are needed in a future sprint, that requires a real INTEGER column migration with `user_version` bump and audit of every consumer reading `timestamp` (analytics, debug exports, `get_history` line 300).

## Todo List

- [ ] **Step 0.0:** `open_durable_immediate()` adopted from Phase 03 Step 0b (or inlined here if not yet merged) *(validation Q3)*
- [ ] **Step 0.1:** Schema migration re-numbers legacy seq=0 rows + creates `uq_messages_session_seq` unique index *(red-team C2)*
- [ ] Test `test_seq_increments_monotonically_for_session` written, failing
- [ ] SELECT max(seq) + insert implemented via `open_durable_immediate()` (NOT `with conn:`) *(red-team C2)*
- [ ] Test passes
- [ ] Pair-insert test passes
- [ ] Concurrent same-session test passes — **multi-process, NOT multi-thread** *(red-team C2)*
- [ ] `open_durable_immediate()` used everywhere (relies on Phase 03 Step 0b)
- [ ] **UNIQUE constraint test passes** — duplicate seq raises `IntegrityError` *(red-team C2)*
- [ ] get_context order test + impl
- [ ] Legacy rows test passes after migration
- [ ] ~~`time.time_ns()` timestamp resolution upgrade~~ — REMOVED *(red-team C5)*
- [ ] Existing `tests/test_conversation_memory_sqlite.py` still green

## Success Criteria

- 6 new tests pass (was 5; added Step 0.1 migration, UNIQUE constraint; removed Step 9 ns-timestamp)
- 50-process stress for 5s: 0 seq collisions; 0 silent duplicates (UNIQUE catches any leakage)
- Hand-run: open 2 browser tabs same session, send fast alternating questions, history shows correct alternation when displayed in admin debug view
- Migration is idempotent: running twice on a migrated DB is a no-op

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Extra SELECT MAX adds latency | Medium | Low | Indexed by session_id; < 1ms typical; measured in Phase 05 |
| `BEGIN IMMEDIATE` blocks reads briefly | Medium | Low | SQLite WAL allows readers during writers; tx scoped tightly |
| `with conn:` was falsely IMMEDIATE | n/a | n/a | Replaced with `open_durable_immediate()` *(red-team C2)* |
| `time_ns()` truncated by REAL column | n/a | n/a | Step 9 removed; seq is authoritative *(red-team C5)* |
| Race leakage produces silent duplicate seq | n/a | n/a | UNIQUE(session_id, seq) constraint surfaces collision as IntegrityError *(red-team C2)* |
| Migration fails on existing duplicate seq=0 rows | Medium | High | Step 0.1 re-numbers BEFORE creating unique index; idempotent (gated by `user_version`) |
| Legacy seq=0 rows ordered weirdly with new rows | n/a | n/a | Migration re-numbers them — no longer all seq=0 |

## Security Considerations

- None new. Correctness improves multi-turn answer quality (prevents wrong-context retrieval).

## Next Steps

- Phase 05 verifies all Sprint 2 phases together
