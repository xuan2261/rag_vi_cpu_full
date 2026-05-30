---
phase: 05
title: "Concurrency safety locks (intra-process)"
status: complete
priority: P1
effort: 4-6h
dependencies: []
---

# Phase 05 — Concurrency safety locks (intra-process)

Findings: **H3 (HIGH)**, **M3** (MEDIUM), **M12** (MEDIUM), **M4** (downgraded to P3/optional — see below). Scope = intra-process (threadpool) only; multi-worker is guarded out by `index_and_run.py:17`.

## Overview
Shared-state hazards on the FastAPI threadpool:
- **H3** (`core/model_initializer.py:321-384`): `load_reranker` has no cache lock (unlike `load_llm`/`load_emb`) → concurrent per-request calls (`pipeline_executor.py:367`) + runtime swap (`models.py:234`) double-load a multi-GB model (OOM) or a reader sees `None`. ADDITIONALLY (red-team F4): `load_reranker` does NOT restore the previous cache on failure — it nulls `_reranker_cache` up front (`:358-360`) then on failure returns `None` (`:381,383`), so a failed swap to a bad path silently disables reranking until restart. `load_llm`/`load_emb` save+restore the previous cache; `load_reranker` does NOT. So "mirror exactly" is wrong — the fix must ADD both the lock AND save/restore-on-failure.
- **M3** (`routes/analytics.py:42,67-71`): `_analytics_store` is a module-global `list` mutated (append `:67` + slice-rebind `:71`) without a lock while 6 handlers iterate `get_analytics_store()` (returns the list un-copied, `:95`) → "list changed size during iteration" / lost records on the threadpool. Note: `record_query` ALSO dual-writes SQLite `AnalyticsBuffer` (`:73-90`) — the in-memory list is partly redundant, but 6 handlers still read it, so it cannot simply be dropped here.
- **M12** (`core/atomic_write.py:5`): fixed `.tmp` suffix (`path.with_suffix(path.suffix + ".tmp")`) → two threads writing the same JSON clobber each other's temp file.
- **M4** (`core/config_values.py:222-226`): `reload()` reassigns ~60 attributes unlocked. **DOWNGRADED to P3/optional** (red-team F2/F7): `reload()` runs only on rare admin `/config` calls (not a hot path); under the GIL each single-attr assignment is atomic, and almost every reader reads ONE attr. A torn read needs a reader comparing ≥2 mutually-dependent attrs DURING an interleaving reload — no such cross-attr invariant has been identified. Build-then-swap is INFEASIBLE anyway: `RAGConfig` is a singleton whose consumers hold `self` directly (per CLAUDE.md "moi module dang giu reference se thay doi ngay"), so you cannot swap the object reference readers already hold without routing every `config.X` through an inner dict — a repo-wide change. See M4 handling below.

## Requirements
- `load_reranker` is guarded by a dedicated `threading.Lock` (double-checked) AND restores the previous working reranker on load failure (so a bad swap doesn't disable reranking).
- `_analytics_store` access is serialized (lock) OR converted to `collections.deque(maxlen=N)` (bounded, thread-safer append) — pick ONE (do not lock AND keep redundancy if a `deque` suffices).
- `atomic_write._write_text_atomic` uses a unique temp name via `tempfile.mkstemp` in the target directory — IN PLACE, with NO file deletion and NO caller changes.
- **M4 (optional/P3):** add a short lock around the bulk reassign in `reload()` ONLY if pursued; otherwise add a docstring note ("reload is admin-rare; single-attr reads are atomic under the GIL") and skip. Do NOT attempt build-then-swap.

## Architecture
- **H3:** add `_reranker_cache_lock = threading.Lock()`; double-checked: check cache under lock, and on the load path save `prev = _reranker_cache` / `prev_path` BEFORE nulling, restore on failure (mirroring the save/restore in `load_llm`/`load_emb` — which `load_reranker` currently lacks). No deadlock risk: `load_reranker` only calls `get_config()` + `FlagReranker(...)`, neither re-acquires this lock.
- **M3:** prefer `collections.deque(maxlen=N)` — bounded, append/iterate are far safer than list-append + slice-rebind. If kept as a list, wrap append+slice+reads in a lock. (Dropping the list entirely in favor of the SQLite buffer is a larger refactor — out of scope here; flag for future.)
- **M12 (KISS, red-team F3 + scope-critic F3):** `tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")` → write → `os.replace`. One-line change in `atomic_write.py`. **Do NOT delete `atomic_write.py`** and **do NOT swap to `core/_atomic_io.py`** — BOTH the "0 importers / dead code" claim AND the "delete duplicate" plan were FALSE: `atomic_write.py` is imported by `tests/test_atomic_write_helper_extraction_preserves_sprint1_behavior.py:4` and `tests/test_model_performance_tracker_throttle_4_thread_race.py:21` (+ 3 prod callers: `app_config.py`, `analytics_store.py`, `model_performance_tracker.py`); `_atomic_io.py` is imported by `tests/test_atomic_io_*` (2 tests). Deleting either breaks the green baseline. The two files also have DIFFERENT signatures (`atomic_write._write_text_atomic(path, content)` vs `_atomic_io._write_text_atomic(path, text, *, encoding)`). Adopting/merging is a separate DRY cleanup, NOT this phase.
- **M4 (optional):** if done, narrow lock around `_load_all()` inside `reload()`. Otherwise docstring-only.

## Related Code Files
**Modify:**
- `core/model_initializer.py:321-384` — add reranker cache lock (double-checked) + save/restore previous cache on failure.
- `routes/analytics.py:42,67-71` (+ `:325-326` reset) — `deque(maxlen)` (preferred) or lock.
- `core/atomic_write.py:5` — unique tmp via `tempfile.mkstemp` IN PLACE (no delete, no caller change).
- (optional, P3) `core/config_values.py:222-226` — narrow lock OR docstring note only.
**Do NOT modify / delete:**
- `core/atomic_write.py` (file) — keep; has 2 test importers + 3 prod callers.
- `core/_atomic_io.py` — keep; has 2 test importers. NOT dead code.
**Read for context:**
- `core/model_initializer.py` `load_llm`/`load_emb` save+restore pattern (`:139,219,297,307`) — the part `load_reranker` is missing.
**Create:**
- `tests/test_reranker_load_is_locked.py`
- `tests/test_analytics_store_concurrent_access.py`
- `tests/test_atomic_write_unique_tempfile.py`
- (optional, only if M4 pursued) `tests/test_config_reload_atomic.py`

## Implementation Steps
1. **(TDD first)** Write the test files (use `ThreadPoolExecutor` + barriers to drive contention):
   - `test_reranker_load_is_locked::test_concurrent_load_reranker_single_instance` — patch `FlagReranker` to count constructions + sleep; N threads call `load_reranker`; assert constructed once.
   - `test_reranker_load_is_locked::test_failed_swap_keeps_previous_reranker` — load a good reranker, then call with a bad path that raises; assert the previous working reranker is still returned (not `None`).
   - `test_analytics_store_concurrent_access::test_concurrent_append_and_iterate_no_error` — threads append while others iterate `get_analytics_store`; assert no exception + bounded size.
   - `test_atomic_write_unique_tempfile::test_concurrent_writes_same_path_no_clobber` — two threads write same path; assert final file valid + no leftover `.tmp`.
   - (optional) `test_config_reload_atomic::test_reader_never_sees_partial_config` — only if a concrete cross-attr invariant is found; else skip M4.
   Run → fail/flaky-fail.
2. Implement: reranker lock + restore-on-failure; analytics `deque`/lock; `mkstemp` in `atomic_write.py`. M4 docstring-or-narrow-lock.
3. Run each test file (loop the flaky concurrency ones) + the existing `test_atomic_write_*`, `test_atomic_io_*`, `test_model_performance_tracker_throttle_4_thread_race` → all green (baseline preserved).

## Todo List
- [ ] Write failing concurrency tests (incl. reranker restore-on-failure)
- [ ] Lock load_reranker (H3) — double-checked
- [ ] Add save/restore-on-failure to load_reranker (H3 — NOT in original "mirror" claim)
- [ ] Bound/serialize _analytics_store (M3) — prefer deque(maxlen)
- [ ] mkstemp unique tmp IN PLACE in atomic_write.py (M12) — no delete, no caller change
- [ ] M4: docstring note OR narrow lock (P3, optional)
- [ ] Green new tests + existing atomic_write/_atomic_io/perf-tracker tests

## Success Criteria
- Reranker loads once under contention AND survives a failed swap (previous model retained); analytics store has no "changed size" error + stays bounded; concurrent same-path writes don't clobber + no `.tmp` left; both `atomic_write.py` and `_atomic_io.py` still import (baseline green).

## Risk Assessment
- **Likelihood Med / Impact High (H3 OOM + recovery gap):** load under lock so duplicates wait (correct — duplicate loads are the OOM risk). The restore-on-failure is the NEW part the original plan missed: without it a bad runtime model swap silently kills reranking. The `test_failed_swap_keeps_previous_reranker` test is mandatory.
- **M12:** `mkstemp` returns an open fd — close it (or use the path) before writing/replacing; ensure the tmp lands in the SAME directory as the target so `os.replace` stays atomic (cross-device rename would fail). No caller touched → zero blast radius.
- **Baseline guard:** the original "delete duplicate / dead code" plan would have broken 4 tests. This revision keeps both files; the existing tests are the regression guard.
- Concurrency tests can be flaky; gate them with deterministic counters/barriers, not sleeps alone.
