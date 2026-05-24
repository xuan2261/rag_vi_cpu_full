# Phase 01 — Rate-limit + SSE Slot Leak + Async Event-Loop DoS Fix

**Created:** 2026-05-21
**Status:** pending
**Priority:** Critical (production blocker)
**Closes:** Critical-1, Critical-2, Critical-3
**TDD:** Yes — every fix has a failing test first

## Context Links

- Overview: `sprint1-critical-fixes-production-blocking-tdd-overview.md`
- Existing primitive: `core/rate_limit.py:24` — `try_acquire_rate_limit()` (atomic SQLite, tested, 0 callsites)
- Existing primitive: `core/sse_concurrency.py` — `acquire_sse_slot()` / `release_sse_slot()`
- Test pattern: `tests/test_rate_limit_atomic_sql.py`, `tests/test_sse_concurrency_limit.py`

## Overview

Three production-blocking DoS surfaces on `/ask` and `/ask/stream`:

1. **No rate-limit, no auth, no slot on `/ask` (sync).** A 200-request curl loop pins all CPU. SSE concurrency cap protects only `/ask/stream`.
2. **`/ask/stream` is `async def` doing FAISS + BM25 + BGE rerank + llama-cpp synchronously inline.** Event loop stalls until streaming generator yields.
3. **SSE slot acquired at line 104 but released only via `BackgroundTask` attached to `StreamingResponse`.** Any exception between `acquire_sse_slot()` and the first `StreamingResponse(...)` leaks the slot permanently. 4 crafted requests exhaust the cap until process restart.

## Key Insights

- `try_acquire_rate_limit` already implemented + tested + atomic via `UPDATE...WHERE last_call<? + rowcount==1` — **just wire it up**, no new primitive needed
- LAN deploy has no trusted proxy → `request.client.host` is the right key (NOT `X-Forwarded-For`)
- FastAPI auto-threadpools `def` handlers but runs `async def` body on the event loop. Either wrap blocking work in `asyncio.to_thread` or convert handler to `def`
- Slot release is reliable when wrapped in `try/finally` at the handler boundary, not when handed off to BackgroundTask

## Requirements

### Functional
- `/ask` and `/ask/stream` reject 503 when rate-limit (per-IP) exceeded
- `/ask/stream` returns 503 when global SSE slot exhausted
- All exception paths in `/ask/stream` release the SSE slot
- Pre-stream blocking work (model load, retrieval, rerank) does not block the event loop

### Non-functional
- Rate-limit window: 5s per IP for `/ask`+`/ask/stream` combined (configurable via `RAGConfig`)
- SSE slot release MUST happen for: `HTTPException`, `ValueError`, generic `Exception`, normal completion, client disconnect mid-stream
- Latency budget: rate-limit check < 5ms (single SQLite UPDATE)
- Per-process SSE counter is acceptable (single-worker deploy verified)

## Architecture

```
HTTP request
    │
    ▼
┌───────────────────────────────────┐
│ try_acquire_rate_limit (per-IP)   │ ← NEW: applies to /ask AND /ask/stream
└─────────┬─────────────────────────┘
          │ granted
          ▼
┌───────────────────────────────────┐
│ acquire_sse_slot (global)         │ ← /ask/stream only, but now wrapped
└─────────┬─────────────────────────┘
          │ try:
          ▼
┌───────────────────────────────────┐
│ asyncio.to_thread(retrieval)      │ ← NEW: don't block event loop
└─────────┬─────────────────────────┘
          │
          ▼
   StreamingResponse + BackgroundTask
          │
          finally: release_sse_slot   ← NEW: guaranteed release
```

## Related Code Files

**Modify:**
- `routes/ask.py` (add rate-limit gate + None-guard, fix slot leak, add `to_thread` wrap)
- `routes/ask_streaming_handler.py` (move `model_tracker.end_session` into `finally`)
- `core/config_values.py` (add `RATE_LIMIT_ASK_WINDOW_SEC` only — NO max-per-window key)

**Create (tests):**
- `tests/test_ask_rate_limit_per_ip.py` (NEW)
- `tests/test_ask_stream_slot_leak_on_exception.py` (NEW)
- `tests/test_ask_stream_event_loop_not_blocked.py` (NEW)

**Read for context:**
- `core/rate_limit.py`
- `core/sse_concurrency.py`
- `routes/state.py` (where shared_db_path lives)

## Implementation Steps (TDD)

### Step 1 — Failing test: `/ask` rate-limit per IP
1. Write `tests/test_ask_rate_limit_per_ip.py::test_per_ip_rate_limit_blocks_burst`
   - 6 requests from same `request.client.host` within 5s → first 1 returns 200, next 5 return 503
   - Different IPs → independent counters
2. Run test → MUST fail (no rate-limit wired)

### Step 2 — Wire rate-limit
**Red Team note (accepted):** `try_acquire_rate_limit` in `core/rate_limit.py:24-30` makes `now` and `window` keyword-only (`*` separator). Positional call raises `TypeError`. Plan body MUST use kwargs.
**Red Team note (accepted):** the rate-limit primitive does synchronous SQLite open/UPDATE/commit/close. Calling it directly from `async def api_ask_stream` blocks the event loop — exactly what Step 6 is supposed to fix. The async path MUST wrap the call in `asyncio.to_thread`.
**Red Team note (accepted):** `request.client` may be `None` (Unix socket / weird transports). Plan body MUST None-guard.

1. In `routes/ask.py`, add **two** helpers — sync gate for the threadpooled handler, async gate for the event-loop handler:
```python
def _acquire_rate_limit_sync(request, state) -> None:
    client = request.client
    host = client.host if client and getattr(client, "host", None) else "unknown"
    key = f"ask:{host}"
    granted = try_acquire_rate_limit(
        state.shared_db_path,
        key,
        now=time.time(),
        window=RAGConfig().RATE_LIMIT_ASK_WINDOW_SEC,
    )
    if not granted:
        raise HTTPException(status_code=503, detail="Server busy, retry shortly")

async def _acquire_rate_limit_async(request, state) -> None:
    await asyncio.to_thread(_acquire_rate_limit_sync, request, state)
```
2. Call from `api_ask` (sync, threadpooled): `_acquire_rate_limit_sync(request, state)` FIRST, before any other work.
   Call from `api_ask_stream` (async): `await _acquire_rate_limit_async(request, state)` FIRST.
3. Add `RATE_LIMIT_ASK_WINDOW_SEC=5.0` to `config_values.py`. Do NOT add `RATE_LIMIT_ASK_MAX_PER_WINDOW` — current primitive is single-shot per window; defining a key for an unimplemented future token-bucket is YAGNI.
4. Add unit test `test_per_ip_rate_limit_handles_missing_client` covering `request.client = None` → bucket key `ask:unknown`, NOT AttributeError.
5. Run test → MUST pass

### Step 3 — Failing test: SSE slot leak on early exception
1. Write `tests/test_ask_stream_slot_leak_on_exception.py::test_slot_released_when_auto_kb_resolution_raises`
   - Patch `maybe_resolve_auto_kb` to raise `RuntimeError` on first call
   - Send 5 `/ask/stream` requests with `kb="auto"`
   - Assert: each returns 5xx, but `acquire_sse_slot()` succeeds for a 6th legitimate caller
2. Add `test_slot_released_on_get_emb_failure`: patch `state.get_emb` to raise; same assertion
3. Add `test_slot_released_on_normal_streaming_completion` (regression — existing behaviour)
4. Run tests → first two MUST fail

### Step 4 — Fix slot leak
1. In `routes/ask.py:97`, refactor `api_ask_stream`:
```python
@router.post("/ask/stream")
async def api_ask_stream(req: AskReq, request: Request):
    state = get_app_state()
    await _acquire_rate_limit_async(request, state)
    if not acquire_sse_slot():
        raise HTTPException(503, "Server busy")
    try:
        return await _build_stream_response(req, request, state)  # all current logic moves here
    except Exception:
        release_sse_slot()
        raise
```
2. `_build_stream_response` returns `StreamingResponse` with `BackgroundTask(release_sse_slot)` for the success path. The `try/except` releases on every failure path; success path releases via BackgroundTask after stream finishes.
3. Edge case: ensure release isn't called twice. Use a one-shot flag wrapper:
```python
def _make_release_once():
    released = {"v": False}
    def _r():
        if not released["v"]:
            released["v"] = True
            release_sse_slot()
    return _r
```
   Pass `_make_release_once()` to both `BackgroundTask` and the except branch.
4. Run all 3 tests → MUST pass

### Step 5 — Failing test: event loop not blocked during retrieval
1. Write `tests/test_ask_stream_event_loop_not_blocked.py::test_health_endpoint_responsive_during_ask_stream`
   - Start a slow `/ask/stream` request (mock `_do_retrieval` to `time.sleep(2.0)`)
   - Concurrently call `/api/v1/health/live`
   - Assert: health endpoint returns within 100ms (event loop not blocked)
2. Run test → MUST fail (current code `await`s nothing during retrieval)

### Step 6 — Wrap blocking work in `to_thread`
1. In `_build_stream_response`, wrap each blocking call:
```python
emb_model = await asyncio.to_thread(state.get_emb, req.emb_model)
canon = await asyncio.to_thread(state.try_canonical_answer, q_norm, emb_model)
auto = await asyncio.to_thread(maybe_resolve_auto_kb, req, state)
llm = await asyncio.to_thread(state.get_llm, req.llm_model)
retrieval_result = await asyncio.to_thread(_do_retrieval, req, state, emb_model, llm, debug_session_id)
```
2. Streaming generator stays async via existing `create_streaming_response_generator_async`
3. Run test → MUST pass

### Step 7 — Failing test: model_tracker session leak on disconnect
1. Write `test_model_tracker_session_ended_on_client_disconnect`
   - Open SSE stream, force client disconnect mid-stream
   - Assert: `model_tracker.active_sessions(emb_model_id)` is empty within 1s
2. Run → MUST fail (current code `end_session` only on success path)

### Step 8 — Move `end_session` into `finally`
1. In `routes/ask_streaming_handler.py`, wrap the generator body:
```python
try:
    yield from _stream_body(...)
finally:
    if not _ended:
        model_tracker.end_session(emb_session_id, {...})
        model_tracker.end_session(llm_session_id, {...})
```
2. Run all phase-01 tests → MUST pass

## Todo List

- [ ] Test `test_per_ip_rate_limit_blocks_burst` written, failing
- [ ] Test `test_per_ip_rate_limit_handles_missing_client` written
- [ ] `_acquire_rate_limit_sync` + `_acquire_rate_limit_async` helpers added to `routes/ask.py`
- [ ] Sync helper wired into `api_ask`; async helper (with `to_thread` wrap) wired into `api_ask_stream`
- [ ] `RATE_LIMIT_ASK_WINDOW_SEC` added to `core/config_values.py` (NO max-per-window key)
- [ ] None-guard on `request.client` covered by test
- [ ] Tests pass
- [ ] Test `test_slot_released_when_auto_kb_resolution_raises` written, failing
- [ ] Test `test_slot_released_on_get_emb_failure` written, failing
- [ ] Test `test_slot_released_on_normal_streaming_completion` written
- [ ] `_build_stream_response` extracted; try/except wraps it
- [ ] One-shot release wrapper in place
- [ ] All 3 slot-leak tests pass
- [ ] Test `test_health_endpoint_responsive_during_ask_stream` written, failing
- [ ] Blocking calls wrapped in `asyncio.to_thread`
- [ ] Event-loop test passes
- [ ] Test `test_model_tracker_session_ended_on_client_disconnect` written, failing
- [ ] `end_session` moved to `finally` in streaming generator
- [ ] All phase-01 tests pass
- [ ] Full pytest pass (no regression)

## Success Criteria

- ≥6 new tests in `tests/test_ask_rate_limit_per_ip.py` + `test_ask_stream_slot_leak_on_exception.py` + `test_ask_stream_event_loop_not_blocked.py`
- Hand-run attack: `for i in $(seq 1 200); do curl -X POST .../ask ...; done` from one IP → first 1 succeeds, rest return 503; service stays responsive for other IPs
- Hand-run attack: 4 crafted bad `/ask/stream` → 6th legitimate request still gets a slot
- `/api/v1/health/live` returns < 100ms even during a slow `/ask/stream`

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| `asyncio.to_thread` changes timing exposes other races | Medium | High | Run full suite; phase-06 has concurrency smoke |
| Rate-limit too aggressive → user can't retry | Medium | Medium | Window 5s/IP is generous; adjustable via env |
| Slot wrapper double-release | Low | Low | One-shot flag covered by tests |
| `request.client` None behind misconfig | Low | Medium | Helper falls back to `"unknown"` bucket key; explicit unit test `test_per_ip_rate_limit_handles_missing_client` |

## Security Considerations

- `request.client.host` is trusted because LAN deploy has no proxy. Document explicitly in README that adding a proxy requires switching to `X-Forwarded-For` AND configuring trusted-proxy list
- Rate-limit DB writes are atomic (existing primitive); no new SQL races introduced
- 503 response body must NOT echo the IP (info disclosure)

## Next Steps

- Phase 02 runs in parallel (different files)
- Phase 06 verification: rerun the 4-bad-request attack and 200-curl loop
