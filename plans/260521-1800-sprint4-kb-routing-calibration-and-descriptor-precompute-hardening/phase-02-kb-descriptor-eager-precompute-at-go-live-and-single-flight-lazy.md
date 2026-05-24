# Sprint 4 Phase 02 — KB Descriptor Eager Pre-compute at Go-Live + Single-Flight Lazy Fallback

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium (first-route latency + staleness)
**Closes:** E-M-2
**TDD:** Yes

## Context Links

- Defect: `core/kb_router.py:97-127` — `_ensure_descriptor_vector` lazily computes embedding on first route call. First user pays embed latency (~200-800ms for BGE-M3). Race when N concurrent users hit a fresh KB at once → N redundant encodes
- Sprint 1 Phase 4 closes E-M-8 (hash drift); this phase closes the latency / cold-start gap

## Overview

When a KB transitions to `go_live=true`, descriptor_vector should be computed and persisted immediately, not lazily on first user route. Two reasons:

1. **Latency:** First user routing through a freshly-promoted KB pays the encode hit synchronously
2. **Staleness signal:** Lazy compute happens silently; admin can't tell whether descriptor matches current model

Fix: eager compute at go-live transition; lazy fallback wrapped in single-flight (one encode per (kb, model_hash) pair); admin endpoint shows "needs recompute" badge.

## Key Insights

- Eager path: hook into KB go-live → trigger `compute_descriptor_vector` → store with `embedding_model_hash`
- Eager path runs on `state.kb_descriptor_executor` (bounded ThreadPoolExecutor, max_workers=2 — same executor as stale-recompute) and only flips `go_live=true` after the encode commits — sync-in-HTTP-thread blew the request budget on first BGE-M3 weight load (5-30s); see [[F-FMA-06]] and Validation Q3
- Lazy fallback: still needed if KB was go-live BEFORE this phase ships, OR descriptor missing for any reason
- Single-flight: dict of `(kb_name, model_hash) → Future`; second caller awaits the same future; `finally: _inflight.pop(key, None)` is mandatory — without cleanup, an exception or timeout permanently jams the route path for that KB ([[F-INFLIGHT]])
- Atomic persist: descriptor_vector + hash written together via `core/_atomic_io._write_text_atomic` shipped by Phase 00 (NOT the Sprint 1 P2 helper, which is module-private to `core/app_config.py` per Sprint 1 P2 line 41/117/341 — see [[F-AD-1]])
- Cross-sprint coupling for stale-recompute: Sprint 1 P4 ships `rebuild_kb_routing_components()` as a **direct function call** from the swap path, NOT a publish/subscribe event API. Phase 02 wires recompute by extending that function, not by subscribing to a non-existent event ([[F-AD-2]])

## Requirements

### Functional
- New helper `kb_descriptor.precompute_for_kb(kb_name, embedding, kb_manager) → bool` — eager path, returns True on success
- Called from KB go-live transition in `routes/knowledge_base.py` **submitted to a bounded ThreadPoolExecutor** owned by AppState (NOT FastAPI BackgroundTasks or asyncio.create_task — both have lifecycle issues for status polling and CPU-bound encode work; see Validation Log Q3); endpoint returns 202 + status URL backed by `state.kb_precompute_status[name] = Future`; `go_live=true` is flipped only AFTER encode commits (resolves the diagram-vs-text contradiction in [[F-FMA-06]])
- TOCTOU guard: precompute re-fetches metadata under the kb_manager lock just before write; aborts if `go_live` was reverted or `sample_queries` mutated between schedule and write — `set_descriptor_vector` accepts new `expected_go_live: bool` guard for the same check inside the persist call ([[F8-SEC]])
- If precompute fails: log structured warning, do NOT block go-live (operator can retry); descriptor will lazy-compute on first route as fallback
- `set_descriptor_vector(kb_name, vec, *, hash: Optional[str] = None, expected_go_live: bool = True) → bool` — `hash` is **optional** (default None) so the existing lazy caller at `core/kb_router.py:124` keeps compiling; lazy caller is updated in Step 6 to pass `current_embedding_model_hash` so descriptors are never written hashless ([[F-AD-3]])
- `KBRouter._ensure_descriptor_vector` wraps embed in single-flight (per-process dict + lock) with mandatory `finally` cleanup ([[F-INFLIGHT]])
- New helper `kb_manager.descriptor_status() → list[dict]` returning `{kb_name, has_descriptor, hash_matches_current, last_recompute_at}` — admin endpoint exposes
- `kb_manager.recompute_stale_descriptors(current_hash)` invoked **directly** from `routes/state.rebuild_kb_routing_components(...)` (Sprint 1 P4) at the end of the swap path; no event-bus, no subscriber registry — match the predecessor sprint's chosen architecture ([[F-AD-2]])

### Non-functional
- Eager compute < 1s per descriptor on warm BGE-M3; **first-call weight load may take 5-30s** — that's why eager runs on the bounded executor, not in the request thread
- Single-flight prevents N-fanout on concurrent first-routes; encode worker MUST clear `_inflight[key]` in a `finally` block whether the future resolved, raised, or timed out
- Atomic write: tmp + os.replace + fsync via `core/_atomic_io._write_text_atomic` from Phase 00 — DO NOT import `core.app_config._write_text_atomic` (private; reach-in violates module boundary)
- Eager precompute and stale-recompute SHARE the same bounded executor `state.kb_descriptor_executor = ThreadPoolExecutor(max_workers=2)`; one concurrency model for both paths. Eager submits register `state.kb_precompute_status[name] = (Future, started_at)` so `GET /kbs/{name}/go-live/status` polls Future state. Stale-recompute uses the queue-cap behaviour: drop + WARN when backlog exceeds `max_inflight=4` ([[F-POOL]])

## Architecture

```
GO-LIVE TRANSITION (admin)
─────────────────────────
POST /kbs/{name}/go-live
    → fut = state.kb_descriptor_executor.submit(precompute_then_flip, name)
    → state.kb_precompute_status[name] = (fut, time.time())
    → return 202 + {status_url: /kbs/{name}/go-live/status}
    │
    └─ executor worker (max_workers=2):
       │
       ├─ precompute_descriptor(name, embedding, kb_manager)
       │   ├─ lock kb_manager
       │   ├─ load metadata (re-read; abort if go_live already True or sample_queries changed)
       │   ├─ build text from KBMetadata
       │   ├─ embedding.encode(text)
       │   ├─ kb_manager.set_descriptor_vector(
       │   │     name, vec,
       │   │     hash=current_hash,
       │   │     expected_go_live=False,   # we're about to flip; reject if anyone else flipped
       │   │   )  [atomic — uses core/_atomic_io._write_text_atomic from Phase 00]
       │   │
       │   └─ on failure → log + continue (non-blocking; lazy fallback owns first user route)
       │
       └─ kb_manager.set_go_live(name, True)  [atomic config write]

GET /kbs/{name}/go-live/status
─────────────────────────────
fut, started_at = state.kb_precompute_status.get(name) or (None, None)
if fut is None:                                   → 404 unknown
elif fut.running():                               → 200 {state:"running", elapsed_ms:...}
elif fut.done() and fut.exception() is None:      → 200 {state:"done"}
elif fut.done():                                  → 200 {state:"failed", error:type(exc).__name__}

LAZY FALLBACK (KBRouter._ensure_descriptor_vector)
──────────────────────────────────────────────────
key = (kb_name, current_hash)
with single_flight_lock:
    fut = _inflight.get(key)
    if fut is None:
        fut = Future()
        _inflight[key] = fut
        producer = True
    else:
        producer = False

if producer:
    try:
        vec = self.embedding.encode(descriptor_text)
        self.kb_manager.set_descriptor_vector(
            kb_name, vec, hash=self.current_embedding_model_hash
        )
        fut.set_result(vec)
    except Exception as exc:
        fut.set_exception(exc)
    finally:
        with single_flight_lock:
            _inflight.pop(key, None)   # MANDATORY — see [[F-INFLIGHT]]

try:
    return fut.result(timeout=2.0)  # bounded wait
except (TimeoutError, Exception):
    # waiter side: ensure key is gone so the next caller retries clean
    with single_flight_lock:
        _inflight.pop(key, None)
    return None

POST-MODEL-SWAP RECOMPUTE  (NO event bus — direct call, SHARED executor)
────────────────────────────────────────────────────
# Sprint 1 P4 owns this function; Phase 02 extends it:
def rebuild_kb_routing_components(state, new_emb_path):
    ...                                # existing P4 work
    new_hash = state.current_embedding_model_hash
    state.kb_descriptor_executor.submit(   # SAME bounded executor as go-live precompute
        state.kb_manager.recompute_stale_descriptors, new_hash
    )

# AppState init (created once per process, shutdown on app exit):
state.kb_descriptor_executor = ThreadPoolExecutor(
    max_workers=2,
    thread_name_prefix="descriptor-recompute",
)
state.kb_precompute_status: dict[str, tuple[Future, float]] = {}
# recompute_stale_descriptors loops sequentially within the worker; on backlog > 4
# it drops + WARN-logs new requests instead of unbounded queueing.
```

## Related Code Files

**Modify:**
- `core/kb_descriptor.py` — add `precompute_for_kb` (or move helper if already there); imports `from core._atomic_io import _write_text_atomic` (Phase 00)
- `core/kb_router.py:97-127` — wrap `_ensure_descriptor_vector` in single-flight; pass `current_embedding_model_hash` to `set_descriptor_vector` so lazy writes always carry the hash ([[F-AD-3]]); replace bare `except Exception: pass` with structured warning so failures aren't invisible
- `core/kb_pkg/descriptor_crud.py:64-75` — extend `set_descriptor_vector(kb_name, vector, *, hash=None, expected_go_live=True) → bool`; reject when `metadata.go_live != expected_go_live` after re-load ([[F8-SEC]])
- `core/kb_manager.py` — add `descriptor_status`, `recompute_stale_descriptors(current_hash)` (loops sequentially under the bounded executor)
- `routes/knowledge_base.py` — submit precompute to `state.kb_descriptor_executor` in go-live handler; populate `state.kb_precompute_status[name]`; add `GET /kbs/{name}/go-live/status` reading Future state; add `GET /kbs/descriptor-status` admin endpoint (uses existing project auth dep `Depends(require_admin)` consistent with sibling routers)
- `routes/state.py` — add `kb_descriptor_executor: ThreadPoolExecutor(max_workers=2)` AND `kb_precompute_status: dict[str, tuple[Future, float]]`; extend `rebuild_kb_routing_components(state, new_emb_path)` (Sprint 1 P4 surface) with a final `state.kb_descriptor_executor.submit(state.kb_manager.recompute_stale_descriptors, new_hash)` call. Both eager-precompute and stale-recompute share the SAME executor.

**Tests (NEW):**
- `tests/test_kb_descriptor_eager_precompute_on_go_live.py`
- `tests/test_kb_descriptor_precompute_failure_does_not_block_go_live.py`
- `tests/test_kb_descriptor_eager_precompute_returns_202_with_status_url.py`
- `tests/test_kb_router_lazy_descriptor_single_flight_no_duplicate_encode.py`
- `tests/test_kb_router_lazy_descriptor_inflight_evicted_on_encode_exception.py`
- `tests/test_kb_router_lazy_descriptor_inflight_evicted_on_timeout.py`
- `tests/test_kb_descriptor_set_vector_rejected_when_go_live_reverted_during_encode.py`
- `tests/test_kb_descriptor_lazy_fallback_persists_with_current_hash.py`
- `tests/test_kb_descriptor_recompute_stale_after_model_swap.py`
- `tests/test_kb_descriptor_recompute_stale_uses_bounded_executor.py`
- `tests/test_kb_descriptor_status_endpoint_admin_only.py`

## Implementation Steps (TDD)

### Step 1 — Failing test: eager pre-compute on go-live (executor-submitted, returns 202)
1. `test_eager_precompute_on_go_live_transition`:
   - Mock embedding (records calls)
   - Create KB with metadata, no descriptor_vector
   - POST `/kbs/{name}/go-live` → assert 202 + `status_url` field in body
   - Assert `state.kb_precompute_status[name]` exists and holds a `concurrent.futures.Future`
   - Poll status URL until `done`
   - Assert: embedding.encode called exactly once
   - Assert: descriptor_vector now persisted, hash matches mock current hash
   - Assert: `go_live=True` only AFTER encode commits (capture timestamp ordering)
2. Run → MUST fail (no eager path)

### Step 1.5 — Phase 00 atomic-write helper landed; verify import
1. Phase 00 ships `core/_atomic_io._write_text_atomic`. NO new helper needed in Phase 02 — use the shared one ([[F-AD-1]])
2. Test: `test_kb_descriptor_atomic_write_replaces_target` (write → assert no partial file on simulated crash via `os.replace` mock) — uses `from core._atomic_io import _write_text_atomic` directly
3. If Phase 00 has not landed yet (out-of-order merge), Phase 02 is BLOCKED — do not inline a duplicate helper

### Step 2 — Implement `precompute_for_kb`
1. Build descriptor text via `DescriptorBuilder.compute_descriptor_text(metadata)`
2. `vec = embedding.encode(text)`
3. Re-fetch metadata under kb_manager lock; abort with structured WARN if `go_live` already flipped or `sample_queries` mutated since the read
4. Persist atomically via `kb_manager.set_descriptor_vector(name, vec, hash=current_hash, expected_go_live=False)` — `hash` and `expected_go_live` are kwargs with safe defaults so existing callers don't break ([[F-AD-3]], [[F8-SEC]])
5. Return True/False
6. Run → MUST pass

### Step 3 — Failing test: precompute failure non-blocking
1. `test_precompute_failure_does_not_block_go_live`:
   - Mock embedding to raise on encode
   - POST go-live → still flips go_live=true after the executor task lands; status URL shows `failed`
   - Assert structured WARNING log captured
2. Run → MUST fail (currently no try-around or blocks)

### Step 4 — Wrap in try/except, log, continue
1. Run → MUST pass

### Step 5 — Failing test: single-flight on concurrent first-route + cleanup on exception
1. `test_lazy_descriptor_single_flight`:
   - 10 threads call `router.route(query)` concurrently for a fresh KB (no descriptor)
   - Assert embedding.encode called exactly once
2. `test_lazy_descriptor_inflight_evicted_on_encode_exception`:
   - encode raises on first call → first waiter gets exception
   - Second call (after first resolves) → encode is invoked again (key was popped); no permanent jam
3. `test_lazy_descriptor_inflight_evicted_on_timeout`:
   - encode hangs > 2.0s → first waiter returns None; `_inflight` empty afterward; subsequent call retries from a clean slate
4. Run → MUST fail (currently N encodes; no cleanup)

### Step 6 — Single-flight implementation
1. `core/kb_router.py`: module-level `_inflight: dict[tuple, Future]` + `_inflight_lock`
2. `_ensure_descriptor_vector`: producer/waiter split per architecture diagram
3. **Producer side: `try / set_result / except → set_exception / finally → _inflight.pop(key, None)`** — cleanup is mandatory ([[F-INFLIGHT]])
4. Waiter side: `fut.result(timeout=2.0)`; on TimeoutError, also defensively `_inflight.pop(key, None)`
5. Lazy caller passes `hash=self.current_embedding_model_hash` to `set_descriptor_vector` so descriptors written via the lazy path always carry a hash ([[F-AD-3]])
6. Replace existing `except Exception: pass` at `core/kb_router.py:125-126` with structured WARN log
7. Run → MUST pass

### Step 7 — Failing test: recompute on model swap (direct call from rebuild_kb_routing_components)
1. `test_recompute_stale_descriptors_after_model_swap`:
   - 3 go_live KBs with hash="old"
   - Call `rebuild_kb_routing_components(state, new_path)` (Sprint 1 P4 surface) with mock new_hash="new"
   - Wait for executor drain
   - Assert: all 3 descriptors recomputed, hash updated to "new"
2. `test_recompute_stale_uses_bounded_executor`:
   - 50 fake go_live KBs flagged stale; each encode mock takes 50ms
   - Call rebuild → assert `state.kb_descriptor_executor` has `max_workers=2` and overall wall-time ≥ 25 × 50ms (not parallelised beyond cap)
3. Run → MUST fail

### Step 8 — Implement direct-call recompute
1. `state.kb_descriptor_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="descriptor-recompute")`; created once at AppState init; shutdown on app shutdown
2. `kb_manager.recompute_stale_descriptors(current_hash)`: walk go_live KBs sequentially within the worker; backlog cap (`_MAX_INFLIGHT=4`) drops + WARN-logs additional submits
3. Wire from inside `rebuild_kb_routing_components` (Sprint 1 P4) — the call is a direct `state.kb_descriptor_executor.submit(...)`, NOT an event subscription ([[F-AD-2]])
4. Run → MUST pass

### Step 9 — Failing test: status endpoint
1. `test_descriptor_status_endpoint_admin_only`:
   - Anon GET `/kbs/descriptor-status` → 401
   - Admin GET → 200 with list
   - Each entry: kb_name, has_descriptor, hash_matches_current, last_recompute_at
2. Run → MUST fail

### Step 10 — Implement status endpoint
1. Add to `routes/knowledge_base.py`
2. `Depends(require_admin)`
3. Run → MUST pass

### Step 11 — Failing test: TOCTOU guard on set_descriptor_vector
1. `test_set_descriptor_vector_rejected_when_go_live_reverted_during_encode`:
   - Mock encode that pauses; mid-pause, separate thread calls `kb_manager.set_go_live(name, False)`
   - Encode resumes → calls `set_descriptor_vector(..., expected_go_live=True)`
   - Assert: returns False, descriptor NOT written, structured WARN captured
2. Run → MUST fail

### Step 12 — Implement expected_go_live guard
1. `set_descriptor_vector(...)` re-loads metadata under lock and rejects if `metadata.go_live != expected_go_live`
2. Run → MUST pass

## Todo List

- [ ] Phase 00 atomic-write helper imported (NOT inlined; NOT Sprint 1 P2 private helper)
- [ ] precompute_for_kb helper with metadata re-fetch under lock
- [ ] set_descriptor_vector accepts hash + expected_go_live (both kwargs, safe defaults)
- [ ] Wired to go-live handler via `state.kb_descriptor_executor.submit(...)` (returns 202 + status URL backed by `state.kb_precompute_status`)
- [ ] `state.kb_precompute_status` dict added; `GET /kbs/{name}/go-live/status` reads Future state
- [ ] Failure non-blocking + logged
- [ ] Single-flight in lazy path with mandatory finally cleanup
- [ ] Lazy fallback writes always carry current hash
- [ ] state.kb_descriptor_executor (max_workers=2) created at AppState init — SHARED by eager precompute AND stale recompute
- [ ] recompute_stale_descriptors (sequential within bounded executor; backlog cap=4)
- [ ] Wired via DIRECT call from rebuild_kb_routing_components (Sprint 1 P4)
- [ ] descriptor_status admin endpoint
- [ ] All 11 tests pass
- [ ] Existing kb_router tests still pass

<!-- Updated: Validation Session 1 - Q3 chose bounded ThreadPoolExecutor over BackgroundTasks/asyncio.create_task; status backed by state.kb_precompute_status dict -->
<!-- Updated: Validation Session 1 - Atomic helper now imported from Phase 00, not inlined -->


## Success Criteria

- All 11 new tests pass
- Hand-run: bring fresh KB go-live; first user route is "comparable to subsequent routes" (no embed hit) — same wording as Phase 05 attack 2 to avoid threshold drift
- 10 concurrent first-routes on a stale KB → 1 encode call
- Encode-exception or 2.0s timeout does NOT permanently jam the route path (subsequent calls retry cleanly)
- Model swap on a 50-stale-KB fleet does NOT spike `/ask` p95 above the Sprint 4 budget (executor caps to 2 workers)

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Eager precompute slows go-live for KB with very long descriptor text | Low | Low | Already executor-submitted; status endpoint surfaces progress; go_live flips only after commit |
| Single-flight deadlock or permanent jam if encode hangs / raises | High (without fix) | High | `finally: _inflight.pop(key, None)`; bounded `result(timeout=2.0)`; producer always calls `set_result` or `set_exception`; ([[F-INFLIGHT]]) |
| Recompute storm fleet-wide on model swap | High at 50+ KBs | High | Bounded `ThreadPoolExecutor(max_workers=2)` SHARED with eager precompute; sequential within worker; backlog drop+WARN at 4; ([[F-POOL]]) |
| Eager precompute and stale-recompute compete for same executor → eager waits behind 50-KB recompute | Medium | Medium | max_workers=2 means 1 worker stays free for eager; if both saturated, status URL surfaces "pending" — admin can see queue depth |
| Descriptor written for KB whose go_live was reverted mid-encode | Medium | Medium | `set_descriptor_vector(expected_go_live=...)` guard re-checks under lock; ([[F8-SEC]]) |
| Sprint 1 P2 atomic helper is module-private; cannot import | Resolved | — | Phase 00 ships `core/_atomic_io._write_text_atomic`; both Phase 01 + 02 import it ([[F-AD-1]]) |
| Sprint 1 P4 ships function call, not event; subscriber API doesn't exist | Certain | Critical (no recompute trigger) | Direct `submit` from inside `rebuild_kb_routing_components`; ([[F-AD-2]]) |
| First-call BGE-M3 weight load (5-30s) blows admin HTTP timeout | Resolved | — | Executor-submitted task + 202 response decouples request budget from encode wall-time; ([[F-FMA-06]]) |
| BackgroundTasks/asyncio.create_task lifecycle issues for status polling | Resolved | — | Validation Q3 chose bounded ThreadPoolExecutor; Future stored in `state.kb_precompute_status` for /status endpoint to poll |

## Security Considerations

- Descriptor pre-compute uses already-trusted KB metadata; no new attack surface
- Status endpoint exposes go-live state — admin-gated

## Next Steps

- Phase 03 tiebreak fix
