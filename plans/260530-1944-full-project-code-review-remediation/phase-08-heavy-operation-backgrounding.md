---
phase: 08
title: "Heavy operation backgrounding with atomic rebuild"
status: complete
priority: P3
effort: 5-7h
dependencies: []
---

# Phase 08 — Heavy operation backgrounding with atomic rebuild

Finding: **M11 (MEDIUM, admin-gated)**. Scope expanded after red-team F1 (atomicity must land BEFORE backgrounding).

## Overview
Two heavy synchronous admin operations block the single worker with no timeout:
- `routes/knowledge_base.py:209` — `/build-index` rebuilds a KB index inline.
- `routes/embedding_migration_routes.py:92` — `/fix-all` rebuilds embeddings for ALL KBs inline.
While one runs, the worker cannot serve `/ask` (whole LAN stalls, not just admin UX). Fix: move them to the existing background executor with a status poll, mirroring `/kbs/{kb}/go-live`.

**CRITICAL pre-requisite (red-team F1) — make the rebuild atomic FIRST.** `build_index_for_kb` (`index_and_run.py:352-360`) overwrites LIVE artifacts in place with NO temp+rename: `faiss.write_index(...)` (`:352`) clobbers the live index, `mj.write_text(...)` (`:353`) clobbers metadata, bm25 pickle at `:359`. `clear_index_cache(kb)` runs only on success (`:382`). Today a failure between `:352` and `:359` (e.g. OOM at `:342`) leaves FAISS updated but BM25/metadata stale → vector-count mismatch, and the admin sees an HTTP 500. **If we background this WITHOUT fixing atomicity, the partial-write corruption becomes SILENT** (admin only polls a status), and because `clear_index_cache` never ran, the in-memory cache may still serve the OLD index while disk holds a NEW-partial one. Backgrounding strictly worsens the existing recovery gap. So: build-to-temp + atomic swap (or snapshot/restore on failure) + `clear_index_cache` in a `finally`, BEFORE/ALONGSIDE backgrounding.

## Requirements
- **Atomicity (do first):** `build_index_for_kb` writes new FAISS/metadata/bm25 to a temp location, then atomically swaps them in together; on any failure the previous index is left intact (no partial state). `clear_index_cache(kb)` runs in a `finally` so cache never serves a stale/partial index.
- `/build-index` and `/fix-all` return quickly (202-style) and run in the background.
- A status poll reports `pending`/`running`/`done`/`failed`.
- **Reuse go-live's ACTUAL mechanism, not an invented job table (red-team F5):** go-live is keyed by **kb_name** with a single `(fut, time)` tuple — `state.kb_precompute_status[kb_name] = (fut, time.time())` (`knowledge_base.py:674`), status read at `:688-704`. There is NO `job_id` concept. So model these as **per-kb_name single-flight** (a second `/build-index` for the same KB is rejected or coalesced, not orphaned). Do NOT introduce a parallel `job_id` registry that contradicts the kb_name-keyed one.
- **Pool isolation:** the executor is `ThreadPoolExecutor(max_workers=2)` shared on `AppState` (`routes/state.py:96-97`). `/fix-all` rebuilds ALL KBs and can hold both workers for minutes, starving real `/kbs/{kb}/go-live` transitions. Either give `/fix-all` its own executor/serialized single-flight, or document + size the pool so go-live isn't starved. Decide explicitly.

## Architecture
Data flow: admin POST → register a per-kb_name single-flight future on the existing executor → return status immediately. Worker thread runs the ATOMIC rebuild; updates the kb_name-keyed status registry (in-memory; single-worker so acceptable). Client polls the existing status route. `/fix-all` iterates KBs but must not monopolize the go-live pool.

## Related Code Files
**Modify:**
- `index_and_run.py:352-360,382` — atomic rebuild: build temp artifacts → atomic swap → `clear_index_cache` in `finally`. (This is the F1 fix; it stands alone even before backgrounding.)
- `routes/knowledge_base.py:209` — `/build-index` → per-kb_name single-flight on the executor; reuse the go-live status registry/route.
- `routes/embedding_migration_routes.py:92` — `/fix-all` → background, isolated from the go-live pool (own executor or serialized).
**Read for context:**
- `routes/knowledge_base.py:674,684,688-704` (go-live: kb_name-keyed `(fut, time)` tuple + status route — the ACTUAL pattern).
- `routes/state.py:96-97` (shared `ThreadPoolExecutor(max_workers=2)` — contention source).
**Create:**
- `tests/test_atomic_index_rebuild.py`
- `tests/test_heavy_ops_run_in_background.py`

## Implementation Steps
1. **(TDD first — atomicity):** `tests/test_atomic_index_rebuild.py`:
   - `test_failed_rebuild_preserves_previous_index` — stub the encode/write to raise mid-way; assert the pre-existing FAISS+metadata+bm25 are unchanged (no partial state) and the cache does not serve a partial index.
   - `test_successful_rebuild_swaps_atomically` — happy path swaps all three artifacts together + clears cache.
   Run → `test_failed_rebuild_preserves_previous_index` FAILS on current in-place code.
2. Implement atomic build-to-temp + swap + `finally: clear_index_cache`.
3. **(TDD — backgrounding):** `tests/test_heavy_ops_run_in_background.py`:
   - `test_build_index_returns_immediately` — slow stub; POST returns promptly, status non-terminal.
   - `test_build_index_reaches_done` — drive stub to completion; status → `done`.
   - `test_second_build_same_kb_is_single_flight` — two `/build-index` for same KB → second is rejected/coalesced, first's status NOT orphaned (matches go-live kb_name keying).
   - `test_fix_all_returns_immediately` — `/fix-all` backgrounds.
   - `test_failed_rebuild_reports_failed_status_generic` — stub raises; status → `failed`, no `str(e)` leak.
   Run → fail.
4. Background both ops on the executor (per-kb_name single-flight); isolate `/fix-all` from the go-live pool.
5. Run both test files + KB/migration regression → green.

## Todo List
- [ ] Write failing atomicity test (failed rebuild preserves previous index)
- [ ] Make build_index_for_kb atomic (temp + swap + finally clear_index_cache)
- [ ] Write failing backgrounding tests (incl. single-flight per kb_name)
- [ ] Background /build-index as per-kb_name single-flight (reuse go-live registry, NO job_id)
- [ ] Background /fix-all isolated from go-live pool
- [ ] Failure path reports failed without leaking str(e)
- [ ] Green tests + regression

## Success Criteria
- A failed rebuild leaves the previous index fully intact (atomicity test green); both heavy ops return immediately; status reaches done/failed; a second same-KB build is single-flight (not orphaned); `/fix-all` does not starve go-live; worker stays responsive; full suite green.

## Risk Assessment
- **Likelihood Med / Impact High (rollback hole — F1):** backgrounding without atomicity converts a visible 500 into silent index corruption + cache/disk divergence. Mitigation: atomicity lands FIRST (its own failing test), `clear_index_cache` in `finally`.
- **Likelihood Med / Impact Med (mechanism mismatch — F5):** modeling jobs by `job_id` while "mirroring" a kb_name-keyed single-slot registry orphans futures on a second same-KB call. Mitigation: use per-kb_name single-flight exactly as go-live does; the single-flight test guards it.
- **Likelihood Med / Impact Med (pool starvation — F5):** `/fix-all` on the shared 2-worker pool blocks go-live transitions. Mitigation: isolate `/fix-all` (own executor or serialized); document pool sizing.
- Breaking API (sync result → status) — flag in PR. In-memory registry does not survive restart — document.
