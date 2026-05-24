# Phase 03 — Session/Conversation Thread-Safety + Embedding Cache Reload Recovery

**Created:** 2026-05-21
**Status:** pending
**Priority:** Critical (production blocker)
**Closes:** Critical-7 (`SessionKBStore` no lock), Critical-11 (`_emb_cache` brick), Critical-15 (`add_exchange` legacy race)
**TDD:** Yes

**Red Team note (accepted):** Original draft had three scope problems:
1. Wrapped `with self._lock:` inside `ConversationSession.add_exchange` — but `add_exchange` lives on the **session dataclass** which has no `_lock` attribute. The lock at `core/conversation_memory.py:194` belongs to `ConversationManager`. Implementation as drafted would `AttributeError` at first call. Lock MUST be held by routing all add-exchange calls through `manager.save_exchange` (or equivalent manager method that owns `_lock`).
2. Steps 7-8 (`_load_sessions` cap enforcement) — already implemented at `core/conversation_memory.py:175,184,272` (`max_sessions=1000` LRU eviction). Cut.
3. Steps 3-4 (`get()` defensive copy) — gold-plating, not Critical-7 root cause. Lock alone closes the RuntimeError race. Cut.

## Context Links

- Overview: `sprint1-critical-fixes-production-blocking-tdd-overview.md`
- `core/session_kb_state.py:73-148` — zero-lock dict mutation
- `core/conversation_memory.py:58-98` — `ConversationSession.add_exchange` (dataclass method, no lock)
- `core/conversation_memory.py:194` — `ConversationManager._lock = threading.RLock()` (lock owner)
- `core/conversation_memory.py:332-432` — `clear_session_history` and `_load_sessions` (manager methods)
- `core/conversation_memory.py:175,184,272` — `max_sessions=1000` cap **already implemented** (do NOT re-add)
- `core/model_initializer.py:290-294` — `del _emb_cache` brick path

## Overview

Three independent thread-safety failures:

1. **`SessionKBStore`** has zero locks. `update()`, `unlock()`, `cleanup_expired()` mutate `self._sessions` concurrently. Cleanup iteration vs. `/ask` write → `RuntimeError: dictionary changed size during iteration`. Compound RMW in `update()` loses concurrent updates.
2. **`ConversationManager.add_exchange` path (legacy mode = production)** is not serialised. The lock attribute lives on the **manager** (`_lock` at `:194`), not on the session dataclass. Two SSE streams on same `session_id` (browser retry, proxy double-fire) interleave inside the manager's add-exchange path → corrupt history → wrong answers.
3. **`load_emb()` `del _emb_cache` before reload.** If `SentenceTransformer(path)` raises (bad path, OOM, transient I/O), global is gone → next call raises `NameError`. Embedding subsystem bricked until restart.

## Key Insights

- All three are CPython-thread-safety issues, not async issues. Use existing `ConversationManager._lock` (RLock at `:194`) for case 2; add new `threading.RLock` to `SessionKBStore` for case 1.
- For Critical-15, prod = legacy in-memory (verified). Lock is mandatory, not optional.
- For Critical-11, `load_llm()` already has the correct pattern (try/restore on except). Mirror it.
- Cleanup iteration must snapshot keys under lock before mutation — the standard fix for dict-during-iteration.
- `max_sessions` cap is **already enforced** at `core/conversation_memory.py:272`; do NOT re-implement.

## Requirements

### Functional
- `SessionKBStore` mutating methods are thread-safe; `cleanup_expired()` does not race with `update()`
- All `ConversationManager` mutator paths that touch session history (`save_exchange`, `clear_session_history`, `_load_sessions`) hold `self._lock`
- The user→assistant exchange pair is added atomically (two appends + `last_active` update under one lock acquisition)
- `load_emb()` does NOT lose `_emb_cache` on reload failure; previous instance remains usable
- Existing `max_sessions` LRU eviction continues to work (no regression)

### Non-functional
- Lock contention: per-session lock NOT required (one global RLock at manager scope OK at current scale)
- Reload-failure path logs original exception with traceback under correlation_id

## Architecture

```
SessionKBStore
  ┌─────────────────────────────┐
  │ self._lock = threading.RLock │
  │ self._sessions: Dict[...]    │
  └─────────────────────────────┘
       │
  All mutations + reads under self._lock:
   update(), unlock(), get(), cleanup_expired()
   cleanup_expired snapshots: keys = list(self._sessions.items())
   under lock; deletes outside iteration

ConversationManager (legacy mode) — lock is on the MANAGER, not the session
  manager._lock = threading.RLock()  (already exists at :194)

  manager.save_exchange(session_id, user, assistant):
      with self._lock:
          session = self._get_or_create_session(session_id)
          session.add_exchange(user, assistant)         # plain dataclass mutation
          session.last_active = now
          if auto_save: self._save_session(session_id)  # disk write under lock

  All callers of session.add_exchange route through manager.save_exchange.
  ConversationSession remains a plain dataclass — no per-session lock.

load_emb(model_path):
    with _emb_lock:
        previous = _emb_cache
        previous_path = _current_emb_path
        try:
            new_cache = SentenceTransformer(model_path)
            _emb_cache = new_cache       ← only assign on success
            _current_emb_path = model_path
        except Exception as e:
            _emb_cache = previous        ← restore on failure
            _current_emb_path = previous_path
            raise
```

## Related Code Files

**Modify:**
- `core/session_kb_state.py` (add RLock to all mutating methods)
- `core/conversation_memory.py:332-351` (lock `clear_session_history`); `:194` lock already exists, route all session mutations through manager methods that hold it; `routes/ask.py:589` callers must call `manager.save_exchange(...)` instead of `session.add_exchange(...)` directly
- `core/model_initializer.py:255-300` (`load_emb` previous/restore pattern, drop `del`)

**Tests (NEW):**
- `tests/test_session_kb_store_concurrent_mutation_thread_safe.py`
- `tests/test_conversation_manager_save_exchange_concurrent_safe.py` (renamed — tests the manager-locked path)
- `tests/test_load_emb_failure_restores_previous_cache.py`

**Cut from this phase (per Red Team note):**
- ~~`tests/test_session_kb_store_get_returns_immutable_snapshot.py`~~ — defensive deepcopy is gold-plating; lock alone closes Critical-7. Caller-mutation hardening is Sprint 3.
- ~~`tests/test_load_sessions_enforces_max_sessions_cap.py`~~ — cap already enforced at `core/conversation_memory.py:272`; no work needed.

## Implementation Steps (TDD)

### Step 1 — Failing test: `SessionKBStore` cleanup vs update race
1. Write `tests/test_session_kb_store_concurrent_mutation_thread_safe.py::test_cleanup_does_not_raise_when_update_concurrent`
   - 50 threads alternate: half call `store.update("s%d" % i, ...)`, half call `store.cleanup_expired()` repeatedly for 2s
   - Assert: no `RuntimeError`, no exception leaks
2. Add `test_compound_update_does_not_lose_concurrent_writes`
   - 20 threads each call `store.update("S", state_with_value=tid)` 100x with same key
   - After all done, store has exactly one entry (last writer wins is OK; partial writes are not)
3. Add `test_get_after_unlock_consistent`
4. Run → `test_cleanup_does_not_raise_when_update_concurrent` MUST fail (RuntimeError expected)

### Step 2 — Add RLock to `SessionKBStore`
1. In `__init__`: `self._lock = threading.RLock()`
2. Wrap every method body in `with self._lock:`
3. In `cleanup_expired`:
```python
with self._lock:
    expired = [k for k, st in list(self._sessions.items()) if st.expired_at(now)]
    for k in expired:
        del self._sessions[k]
```
4. Run tests → MUST pass

**Cut (per Red Team):** Steps 3-4 (defensive `get()` copy) — gold-plating, lock alone closes Critical-7's "dictionary changed size during iteration" RuntimeError. Caller-mutation hardening is Sprint 3.

### Step 3 — Failing test: concurrent `save_exchange` does not interleave the user/assistant pair
1. Write `tests/test_conversation_manager_save_exchange_concurrent_safe.py::test_concurrent_same_session_does_not_interleave_user_assistant`
   - 2 threads call `manager.save_exchange("S", f"user-{tid}", f"asst-{tid}")` 200x each
   - Assert: history has exactly 800 entries; for every i, `history[2i]` is `user-X` and `history[2i+1]` is `asst-X` from same thread (pair atomic)
2. Add `test_clear_session_history_does_not_raise_under_concurrent_evict`
3. Run → all MUST fail

**Red Team note (accepted):** Original draft wrapped `with self._lock:` inside `ConversationSession.add_exchange`. The session is a dataclass with no `_lock`. The lock at `core/conversation_memory.py:194` belongs to `ConversationManager`. Implementation MUST route session-mutation calls through manager methods that own `_lock`, not bolt a non-existent lock onto the dataclass.

### Step 4 — Lock all `ConversationManager` mutators that touch session history
1. Identify the manager's existing public mutator paths (e.g., `save_exchange`, or whichever method is the canonical "add a user/assistant pair to history" entry point — verify by reading `core/conversation_memory.py:74-98` + `:194` + `:332-432`).
2. Wrap the full body of each in `with self._lock:` — the wrap covers: `_get_or_create_session`, `session.add_exchange(...)`, `session.last_active = now`, optional `_save_session(session_id)` disk write.
3. `clear_session_history`: same — wrap body in `with self._lock:`.
4. **Audit callers** of `session.add_exchange(...)` (specifically `routes/ask.py:589` per overview context) — they MUST call `manager.save_exchange(...)` (or equivalent manager method) instead, so the lock is acquired. Direct calls to `session.add_exchange(...)` from request handlers bypass the lock and reintroduce Critical-15.
5. `ConversationSession` stays a plain dataclass with no lock; it is mutated only inside manager methods that hold `_lock`.
6. Run tests → MUST pass

**Cut (per Red Team):** Original Steps 7-8 (`_load_sessions` cap enforcement) — `core/conversation_memory.py:175,184,272` already implements `max_sessions=1000` LRU eviction. Re-implementing risks regressing the existing tested path. If the existing eviction policy is wrong (not LRU-by-mtime), file as a separate Sprint-2/3 finding.

### Step 5 — Failing test: `load_emb` failure does not brick
1. `tests/test_load_emb_failure_restores_previous_cache.py::test_failed_reload_keeps_previous_cache`
   - Pre-load valid embedding model
   - Patch `SentenceTransformer` to raise `RuntimeError("OOM")` for second call
   - Call `load_emb("/some/other/path")` → expect exception
   - Call `load_emb("/original/path")` → returns cached previous instance, no `NameError`
2. Add `test_failed_reload_logs_with_correlation_id`
3. Run → MUST fail (current code `del`s the global)

### Step 6 — Refactor `load_emb` to mirror `load_llm`
1. Drop `del _emb_cache`
2. Pattern:
```python
with _emb_lock:
    if _emb_cache is None or model_path != _current_emb_path:
        previous_cache = _emb_cache
        previous_path = _current_emb_path
        try:
            new_cache = SentenceTransformer(model_path)
            _emb_cache = new_cache
            _current_emb_path = model_path
            return new_cache
        except Exception as e:
            _emb_cache = previous_cache
            _current_emb_path = previous_path
            rag_logger.error("MODEL_INIT", f"Embedding reload failed: {e}", exc_info=True)
            raise
    return _emb_cache
```
3. Run tests → MUST pass
4. Verify existing tests `test_model_state_propagation` etc. still pass

## Todo List

- [ ] Test `test_cleanup_does_not_raise_when_update_concurrent` written, failing
- [ ] Test `test_compound_update_does_not_lose_concurrent_writes` written, failing
- [ ] `SessionKBStore` has `threading.RLock`, all methods wrapped
- [ ] Cleanup snapshots keys before deletion
- [ ] All `SessionKBStore` tests pass
- [ ] Test `test_concurrent_same_session_does_not_interleave_user_assistant` written, failing
- [ ] `ConversationManager.save_exchange` (and equivalent canonical add-exchange entry point) wraps the user/assistant pair + `last_active` + optional disk write under `self._lock`
- [ ] `clear_session_history` lock-wrapped
- [ ] All callers of `session.add_exchange(...)` audited and routed through `manager.save_exchange(...)` (start with `routes/ask.py:589`)
- [ ] Test `test_clear_session_history_does_not_raise_under_concurrent_evict` passes
- [ ] All `ConversationManager` tests pass
- [ ] Test `test_failed_reload_keeps_previous_cache` written, failing
- [ ] `load_emb` previous/restore pattern in place
- [ ] All `load_emb` tests pass
- [ ] Full pytest pass (no regression in `test_conversation_memory*`; existing `max_sessions` LRU test still green)

## Success Criteria

- ≥6 new tests across 3 files (`test_session_kb_store_concurrent_mutation_thread_safe.py`, `test_conversation_manager_save_exchange_concurrent_safe.py`, `test_load_emb_failure_restores_previous_cache.py`)
- Stress test: 50 threads × 2s × `SessionKBStore.update`/`cleanup_expired` → 0 RuntimeError
- Hand-run: 2 SSE streams with same `session_id` from same browser (open two tabs) → conversation history shows correct alternation
- Hand-run: rename embedding model dir, call `/models/change` → 500 returned but service stays alive; revert path, retry → success

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| RLock deadlock on re-entry | Low | High | Use `RLock`, not `Lock`; re-entry from same-thread is safe |
| Caller of `session.add_exchange` missed in audit | Medium | High | Grep `session.add_exchange\|\.add_exchange(` exhaustively; deprecate direct dataclass mutation in code review |
| Disk write under lock blocks other sessions | Medium | Medium | `_save_session` is small JSON write to local disk; current scale tolerates; revisit if profile shows contention |
| `_emb_cache` previous becomes stale (different dim than `_current_emb_path` string) | Low | Medium | restore both `_emb_cache` AND `_current_emb_path` together |

## Security Considerations

- `_load_sessions` cap (already implemented) prevents boot-time OOM via attacker writing many session files (if storage_dir ever becomes user-writable)
- Logs from `load_emb` failure must NOT echo full file path of attempted reload (info disclosure — but this stays internal log; HTTP info-disclosure sweep is deferred to Sprint 3 per Phase 05 scope cut)

## Next Steps

- Phase 04 runs in parallel
- Phase 06 runs the multi-tab UX scenario by hand (covered by attack reruns in Phase 06)
