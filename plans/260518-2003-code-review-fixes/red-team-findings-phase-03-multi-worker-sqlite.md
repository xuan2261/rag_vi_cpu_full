# Red Team — Phase 03 Multi-Worker SQLite Migration

**Reviewer:** Adversarial / distributed-systems
**Date:** 2026-05-18
**Plan target:** `plans/260518-2003-code-review-fixes/phase-03-multi-worker-shared-state-migration.md`
**Verdict (TL;DR):** Plan correct in direction but **NOT mergeable as written**. 6 critical gaps that will produce data loss, flaky tests, or 5xx storms in production. Several researcher pitfalls (P1-P8) only partially addressed.

---

## Critical Race Conditions / Data Loss (must fix before merge)

### H1. `synchronous=NORMAL` + WAL = silent loss of last conversation exchange on crash

- **Plan section:** Architecture, "PRAGMA synchronous=NORMAL"
- **Failure scenario:**
  1. User sends message → /ask handler writes assistant reply to `conversation_messages`.
  2. Power loss / OOM / `taskkill` before next WAL fsync.
  3. SQLite WAL with `synchronous=NORMAL` does NOT fsync on each commit; only at checkpoint.
  4. On restart, last N committed transactions (since last checkpoint) are gone.
  5. User sees their prior turn missing → asks the model "tại sao quên?". Model has no context → produces incoherent follow-up.
- **Why plan misses it:** Plan applies one PRAGMA globally. NORMAL is correct trade-off for analytics/rate-limits/metrics (telemetry, replayable), wrong for conversation history (user-facing source-of-truth).
- **Required mitigation:**
  - Either run conversation_messages in a separate connection with `synchronous=FULL`, or
  - Force `PRAGMA wal_checkpoint(TRUNCATE)` after every conversation INSERT (heavy), or
  - Document loss-window explicitly and have UI fetch+confirm last-message-id after reconnect.
- **Severity:** HIGH. Plan currently presents NORMAL as a free win — it isn't.

---

### H2. Cross-worker `/models/change` propagation SLA is unprovable as designed

- **Plan section:** "AppState reads `model_state` table với 5s TTL cache" + Test `test_model_state_propagation` ≤10s
- **Failure scenario:**
  1. T=0: worker A writes `model_state.value = "/path/B.gguf"`, signal_at=T.
  2. Worker C cache last refreshed at T-4.9s; next read at T+0.1s still returns old `_cached_value` because TTL not yet expired (`now - last_check < 5s`).
  3. Worker C's next refresh: T+5.0s — reads new path. Cache hit valid until T+10s.
  4. Request hits worker C at T+9.9s → sees old path. Test SLA = 10s. Within margin.
  5. **But** llama-cpp model load is 30-60s. During load, worker C cannot answer. So actual user-visible propagation = 5s detect + 30-60s load = 35-65s.
- **Why plan misses it:** "Propagation < 10s" conflates "metadata visible" vs "model serving". Test asserts metadata only.
- **Required mitigation:**
  - Add explicit graceful-reload path: drain in-flight requests, swap, then signal "ready". Track per-worker `model_ready_at` field.
  - Document user-visible SLA = "up to 60s after change submission, requests may serve old model OR queue/503".
  - Test must spawn an /ask request mid-load and assert behavior (not just metadata read).
- **Severity:** HIGH for UX claim; MEDIUM for correctness.

---

### H3. Rate-limit "exactly 1 succeeds" test is non-deterministic without an atomic SQL pattern

- **Plan section:** Success criteria — "4 simultaneous `/api/v1/cache/clear` → exactly 1 succeeds"
- **Failure scenario (plan does NOT specify SQL):**
  ```
  T0: 4 workers each: SELECT last_call FROM rate_limits WHERE key='cache_clear'
  T0+: each reads last_call < (now - 60), all see "stale" → all 4 enter critical section
  T1: each does UPDATE rate_limits SET last_call=now WHERE key='cache_clear'
  → 4× cache cleared. Test fails.
  ```
- **Why plan misses it:** Says "rate_limits qua SQLite" but never specifies the query is atomic.
- **Required mitigation:**
  - Use `UPDATE rate_limits SET last_call=? WHERE key=? AND last_call<?` then check `cursor.rowcount==1` — only one writer wins.
  - Wrap in `BEGIN IMMEDIATE` so 3 of 4 workers hit busy_timeout-bounded contention (and at most one rowcount=1).
  - Test must spawn 4 multiprocessing.Process AND assert exactly 1 success — flakiness if not atomic SQL.
- **Severity:** HIGH — security/rate-limit primitive being non-atomic = trivial DoS bypass with concurrent requests.

---

### H4. Conversation memory ordering on concurrent inserts — `timestamp REAL` ties + ORDER BY non-deterministic

- **Plan section:** "ConversationManager backed by SQLite, ordered by timestamp"
- **Failure scenario:**
  1. Same `session_id` across workers (multi-tab / browser reload races).
  2. Worker A inserts user message at `time.time() = 1763473829.123456`.
  3. Worker B inserts assistant reply (from previous request, slow LLM) at `1763473829.123456` — same microsecond on Windows where `time.time()` resolution is ~16ms (`GetSystemTimeAsFileTime`).
  4. `ORDER BY timestamp` → SQLite returns in INSERT order (rowid tiebreaker), but plan's get_history may use `ORDER BY timestamp DESC LIMIT 20` and slicing — second worker's row may sort BEFORE first worker's "user" row depending on rowid race.
  5. Result: history rendered as `[assistant, user, assistant, user, ...]` instead of `[user, assistant, ...]` → prompt template breaks role alternation → LLM confused.
- **Why plan misses it:** Test `test_messages_ordered_by_timestamp` only tests sequential inserts. No multi-process ordering test.
- **Required mitigation:**
  - Use `INTEGER PRIMARY KEY AUTOINCREMENT` (id) as tiebreaker: `ORDER BY timestamp, id`.
  - Or use monotonic counter per session via `SELECT MAX(seq) FROM conversation_messages WHERE session_id=?` inside transaction.
  - On Windows, `time.time()` resolution may be 15.6ms — collisions realistic at moderate QPS.
- **Severity:** HIGH for correctness when multi-tab/multi-worker sessions exist.

---

### H5. Conversation session unbounded growth — plan deletes nothing

- **Plan section:** Architecture mentions `conversation_sessions` and `conversation_messages` tables but no retention strategy
- **Failure scenario:**
  1. Old in-memory implementation has `_cleanup_expired` thread + 30-min timeout + 1000-session cap.
  2. SQLite migration moves data to disk but plan does NOT specify:
     - Who deletes expired sessions? Per-worker cleanup thread = 4 threads competing on DELETE.
     - Cap enforcement: `MAX_SESSIONS=1000` becomes meaningless if all workers create sessions independently.
  3. After 1 week of LAN deployment: tens of thousands of sessions, unbounded `conversation_messages` table → query slowdown, full disk.
- **Why plan misses it:** Phase 03 focuses on cross-worker visibility; retention/cleanup strategy not part of any TDD cycle.
- **Required mitigation:**
  - One worker (worker_id=0 by env) runs cleanup; others skip. Or use SQL `DELETE FROM ... WHERE last_active < ?` with `ON CONFLICT DO NOTHING` semantics.
  - Add index on `conversation_sessions.last_active` (plan has zero index DDL).
  - TDD cycle for "session cleanup deletes both session and orphan messages".
- **Severity:** HIGH — silent operational debt.

---

### H6. In-worker race fix list is INCOMPLETE — researcher findings C5, C6 partially unaddressed

Cross-reference with `plans/reports/code-review-state-infra.md`:

| Finding | Plan addresses? | Risk |
|---------|----------------|------|
| C1 app_config save unlocked | YES (INSERT OR REPLACE) | OK |
| C2 kb_name path traversal | NO (deferred to Phase 01) | Confirm Phase 01 ships first |
| C3 model_performance JSON | YES (SQLite migration) | OK conditionally — see H7 below |
| C4 PromptManager.reload clear-then-load | YES (atomic swap) | OK |
| **C5 conversation_memory.save_exchange outside lock** | PARTIAL — SQLite migration moves storage, but `session.add_exchange` in-memory path still mutates `deque` outside lock if hybrid mode used | Verify ConversationManager NO LONGER holds in-memory `sessions` dict; pure SQLite read on every call |
| **C6 RAGCache vstack rebuild under lock** | NO — plan says "in-process, accepted trade-off" | Acceptable IF documented; plan does not document expected hit-rate degradation per P6 |

- **Required mitigation for C5:** ConversationManager redesign should DROP the in-memory `self.sessions` dict entirely. Otherwise multi-worker still inconsistent (each worker has its own dict on top of SQLite). Plan does not say "remove in-memory cache".
- **Required mitigation for C6:** Add measurement step: log `cache_hit_rate` before+after migration. Define threshold (e.g. ≥30% retained). If drops below, escalate.

---

## Performance Cliffs

### P1. WAL checkpoint contention under 4 writers

- SQLite default `PRAGMA wal_autocheckpoint=1000` (pages). Under 4 workers each writing analytics + rate_limits + conversation + model_metrics, WAL grows fast.
- Checkpoint blocks writers briefly; with 4 concurrent writers + 5000ms busy_timeout, busy_timeout exhaustion possible during checkpoint storm.
- **Plan does not specify:**
  - `wal_autocheckpoint` value
  - Whether checkpoint is manual (`PRAGMA wal_checkpoint(PASSIVE/RESTART/TRUNCATE)`) or auto
  - Whether one designated worker performs aggressive checkpoint to keep WAL bounded
- **Mitigation:** Pin `wal_autocheckpoint=2000`; have leader worker run `PRAGMA wal_checkpoint(TRUNCATE)` every 60s during low traffic.

### P2. Single-writer WAL bottleneck on `/ask` write throughput

- Plan: every /ask now triggers `INSERT INTO conversation_messages` + `INSERT INTO analytics_events` (or batched) + `UPDATE conversation_sessions.last_active` + potentially `INSERT INTO model_metrics`.
- WAL allows 1 writer + N readers. 4 worker processes = serialized writes on this DB.
- At 50 req/s with 2 INSERTs each = 100 writes/s on a single SQLite DB. SQLite handles ~1000 writes/s under WAL, but with `BEGIN IMMEDIATE` the contention is real.
- **Plan claim:** "100 concurrent /ask requests load test pass" — pass means what? Latency? Error rate?
- **Required mitigation:**
  - Define explicit p95/p99 latency target for write-heavy endpoints under load.
  - Consider splitting into multiple DB files (analytics.db separate from state.db) — readers/writers don't compete.
  - Batch all writes per /ask into one transaction.

### P3. Analytics 5s buffer = stale dashboard data + lost events on crash

- Plan: "Analytics qua SQLite, batched insert every 5s"
- During the 5s buffer window:
  - Events live only in worker process memory.
  - Worker crash → 5s of analytics gone.
  - `/api/analytics/overview` queries SQLite → misses unflushed events → operator sees inconsistent count.
- **Failure scenario:** Operator runs load test, watches dashboard, sees 95 events instead of 100. Spends 30 min debugging fictional bug.
- **Required mitigation:**
  - Document buffer behavior in `/api/analytics/overview` response (include `pending_count`).
  - Reduce buffer to 1s (per plan risk-mitigation but not in main implementation).
  - On worker shutdown signal, flush buffer.

### P4. Antivirus / Windows Defender on `*.db-wal` causes transient SQLITE_BUSY

- Windows local NTFS + WAL: WAL/SHM files are continuously rewritten. Windows Defender Real-Time Protection scans on close → micro-pauses on file handle ops.
- Symptom: random `SQLITE_BUSY` returns even with busy_timeout=5000 because the OS-level lock isn't held by another SQLite process — it's the AV.
- **Plan does not address.**
- **Mitigation:** Document deployment requirement: "Add `data/shared_state.db*` to Defender exclusions; run installer with `Add-MpPreference -ExclusionPath`."

### P5. WAL file location requirement (not on network share)

- Plan risk section mentions "must be on local disk" — good, but no enforcement.
- **Required mitigation:** At startup, check `os.path.realpath(db_path)` and warn/fail if path is on a UNC / network drive. WAL is broken on SMB.

---

## Operational Risks (rollback, migration timing, etc.)

### O1. No rollback path defined

- Plan: schema version=1 (PRAGMA user_version). Forward migrations supported, backward NOT.
- **Failure scenario:**
  1. Phase 03 deployed Friday 17:00.
  2. By Saturday users report missing conversation history (H1 bug).
  3. Decision: roll back to Phase 02 release.
  4. But: Phase 03 archived `app_config.json` to `.bak`, deleted live JSON. Phase 02 binary expects JSON.
  5. Rollback = restore `.bak` → loses any Phase 03 settings changes made between deploy and rollback.
- **Required mitigation:**
  - Plan must explicitly state: "Keep `.bak` for 2 sprints. Rollback procedure: stop service → mv .bak back → restart."
  - Or: Phase 03 reads from BOTH SQLite and JSON during transition window (dual-read), only writes to SQLite. Allows graceful rollback.

### O2. Migration timing during live server

- Plan does NOT specify WHEN migration runs:
  - At Worker 0 startup before binding port? Other workers wait on `init_schema`?
  - Per-worker (race condition: 4 workers simultaneously call `CREATE TABLE IF NOT EXISTS` → fine; but `INSERT OR REPLACE` from JSON → 4× duplicate writes)?
  - One-shot script BEFORE deployment (operator must remember)?
- **Failure scenario:** Operator restarts service with `--workers 4`. All 4 spawn, all 4 try to migrate JSON → SQLite. Race on `app_config.json` archive: first to finish renames to `.bak`, others get `FileNotFoundError` and abort. App boots in inconsistent state.
- **Required mitigation:**
  - Migration script is a SEPARATE entrypoint (`scripts/migrate_to_shared_store.py`) operator runs BEFORE starting uvicorn. Document in deployment guide.
  - Schema init (`CREATE TABLE`) is per-worker but uses `BEGIN IMMEDIATE` so only one DDL writer runs.
  - Add startup check: if `app_config.json` exists AND `app_config` table empty → refuse to start ("run migration first").

### O3. Schema version mismatch crash loop

- Plan: PRAGMA user_version=1.
- **Failure scenario:** Future Phase 06 bumps to user_version=2 (adds column). Operator deploys Phase 06, finds bug, rolls back binary to Phase 03. Phase 03 sees user_version=2 → what does it do?
- Plan does not specify version-check policy.
- **Required mitigation:**
  - On startup: if `db_version > app_max_version` → log warning + refuse to start (don't risk corrupting newer schema).
  - If `db_version < app_min_version` → run migration up.

### O4. `.bak` retention and cleanup

- Plan: archives originals to `.bak`. No retention policy.
- After 6 months: `app_config.json.bak`, `model_performance.json.bak`, `conversations/*.json.bak` accumulate, no documentation on whether safe to delete.
- **Required mitigation:** Plan must state retention (e.g. "delete `.bak` after Phase 03 ships in production for 30 days, automated via cleanup job").

---

## Test Coverage Gaps

### T1. `multiprocessing.Process` on Windows uses `spawn` → 4× model load → CI OOM

- Plan tests use `from multiprocessing import Process`.
- Windows default start method = `spawn` (not `fork`). Each child re-imports the entire app, reloads llama-cpp model, FAISS index, BGE reranker.
- 4 child processes × ~3 GB (LLM + index + reranker) = 12 GB minimum. CI runners typically 4-8 GB.
- **Fix:** Mock model loading in concurrent tests (don't load real models). Test only the SQLite layer in isolation. Or use threading.Thread for in-process tests + dedicated multiprocess tests with model-loading disabled.

### T2. `tmp_db_path` fixture must be picklable across `spawn`

- Plan's TDD cycles call multiprocessing.Process(target=worker, args=(tmp_db_path,)).
- pytest fixtures live in master process. `tmp_db_path` (a `Path` object from `tmp_path_factory`) IS picklable, but the path string is enough.
- **Verify:** subprocess receives plain str path, not the fixture object. Plan does not show subprocess setup → tests will fail with `PicklingError` if `tmp_db_path` returns custom object.

### T3. `test_model_state_propagation` 10s SLA flaky

- 5s TTL cache + 5s reload signal poll = up to 10s lag. Test asserts `<=10s`.
- Scheduler jitter on Windows (15.6ms timer resolution) + GIL contention + AV scan = realistic to see 10.2s. Test flaky.
- **Fix:** Either tighten SLA to 5s with reload-signal-driven invalidation (don't wait for TTL), or relax to 15s with documented justification.

### T4. `test_rate_limit_cross_worker` non-determinism

- Plan: "exactly 1 succeeds" — depends on H3 fix landing. Without atomic UPDATE pattern, test will be flaky.
- **Fix:** Test must verify the SQL pattern, not just the count. Or assert `0 < success_count <= 1` and `total_responses == 4`.

### T5. No tests for migration FAILURE modes

- Plan tests: "run twice no-op", "archives originals". No tests for:
  - Disk full during archive
  - Permission denied on `app_config.json` (Windows ACL)
  - Corrupted JSON input → migration aborts cleanly?
  - Mid-migration crash → next run resumes or duplicates?
- **Fix:** Add `test_migration_partial_failure` that simulates each failure mode.

### T6. No load test specification

- Plan success criteria: "Manual: 4 workers, 100 concurrent /ask → analytics endpoint shows 100 events".
- "Manual" = won't run in CI = will regress silently.
- **Fix:** Codify load test as automated pytest using `httpx.AsyncClient` or `locust` — assert p95 latency, error rate, eventual consistency window.

---

## Specific Researcher P1-P8 Verification

Cross-reference `researcher-260518-sqlite-shared-state-multi-worker-patterns.md` (cited by plan):

| ID | Pitfall | Plan addressed? | Quality |
|----|---------|-----------------|---------|
| P1 | Analytics list mutation | YES — SQLite + buffered insert | OK; see P3 above (5s window) |
| P2 | Rate limit shared state | YES — rate_limits table | INCOMPLETE — see H3 (atomic SQL not specified) |
| P3 | Conversation memory ordering | PARTIAL — see H4 (timestamp tie-break missing) | NEEDS FIX |
| P4 | Model performance tracker | YES — model_metrics table | OK; verify lock+save correctness |
| P5 | App config atomic write | YES — INSERT OR REPLACE | OK |
| P6 | RAGCache numpy embeddings unsharable | YES — keep per-worker, accepted | INCOMPLETE — no measurement of hit-rate degradation |
| P7 | Llama-cpp not picklable, only metadata | YES — model_state stores path only | INCOMPLETE — see H2 (no graceful reload, no drain) |
| P8 | Conversation messages ordering with sliding window | PARTIAL — see H4 | NEEDS FIX |

**Net:** 3 of 8 researcher pitfalls only partially addressed (P3, P6, P7, P8).

---

## What Plan DOES Cover Well

- TDD-first discipline (tests before migration code)
- Idempotent schema init (`CREATE IF NOT EXISTS` + `PRAGMA user_version`)
- Recognition that RAGCache numpy tier cannot migrate (P6)
- Recognition that llama-cpp instance cannot be shared (P7)
- WAL + busy_timeout + check_same_thread=False trio is the correct baseline
- `.gitignore` for `*.db*` mentioned
- Per-worker connection pattern (no pool library) — appropriate for SQLite
- Sprint split: foundation first, then state propagation
- Migration script idempotent + archive originals
- Includes in-worker race fixes (chunk copy, logger keying, debugger uuid) alongside state migration

---

## Verdict

**Block merge** until at least the following land:

1. **H1** — Choose synchronous level per table OR document conversation-loss window
2. **H3** — Specify atomic UPDATE pattern for rate-limit (with cursor.rowcount check)
3. **H4** — Add `(timestamp, id)` ordering tiebreak; multi-worker ordering test
4. **H5** — Define session retention/cleanup strategy + SQL indexes
5. **H6** — Confirm ConversationManager drops in-memory `sessions` dict entirely
6. **O1, O2** — Rollback procedure + migration entry point documented
7. **T1** — Multi-process tests must mock model loading (CI sustainability)
8. **P5** — Reject network-drive `db_path` at startup

**Acceptable as-is (with documented trade-offs):** P3 buffer staleness, P5 WAL fragmentation, P6 cache hit-rate degradation — provided documentation is added.

**Plan trajectory:** Direction is right (SQLite + WAL is the correct tool). Implementation discipline gaps above are typical of "first multi-worker migration" — they're caught by exactly this kind of red-team review.

---

## Unresolved Questions

1. **Conversation memory:** does the plan intend ConversationManager to be pure-SQLite (read on every call) or hybrid (in-memory cache + SQLite write-through)? Critical for H6 resolution. Default in plan unclear from "back ConversationManager với conversation_sessions/_messages tables".
2. **Worker leader election:** for cleanup tasks (P1 analytics flush, H5 session cleanup, P1 WAL checkpoint), which worker runs them? Plan doesn't specify. Options: env var `LEADER_WORKER=0`, advisory lock via `SELECT * FROM cleanup_leader FOR UPDATE`, or per-worker quorum.
3. **DB file size cap:** with no retention defined for analytics_events, model_metrics tables, what's the disk-usage budget on the LAN-deployed appliance? Plan should target e.g. ≤500 MB after 1 year.
4. **multiprocessing.Process spawn overhead:** is the test infra prepared to spawn 4 workers WITHOUT loading models? Phase 00 conftest may need a `LIGHT_BOOT=1` env flag honored by `model_initializer`.
5. **Concurrent migration safety:** if operator accidentally runs `migrate_to_shared_store.py` while `uvicorn --workers 4` is up — plan does not specify a lockout mechanism (e.g. PID file, advisory lock).

