# Sprint 2 Phase 01 — Async Sweep: Wrap Blocking SQLite and File-IO Calls in Routes

**Created:** 2026-05-21
**Status:** pending
**Priority:** Critical (latency / DoS class)
**Closes:** Critical-10 (synchronous SQLite + commit() on FastAPI async event loop)
**TDD:** Yes

## Context Links

- Sprint 2 overview: `sprint2-data-integrity-async-sqlite-tdd-overview.md`
- Sprint 1 Phase 01 already wrapped `/ask/stream` retrieval in `asyncio.to_thread` — this phase extends the pattern across ALL routes that touch stores
- Stores blocking the loop: `core/app_config_store.py`, `core/model_metrics_store.py`, `core/model_state_store.py`, `core/analytics_store.py` (writer thread; OK), `core/shared_store.py` (5 PRAGMAs per connect)

## Overview

Every async route handler that calls a store function executes blocking SQLite I/O on the event loop. Each call:
- Opens a fresh connection (5 PRAGMAs round-trip)
- Runs INSERT/UPDATE
- `commit()` with `synchronous=FULL` → fsync

50 concurrent requests × 5ms blocking each = ~250ms event-loop stall. Health probes timeout, queue depth grows, p95 spikes.

## Key Insights

- `asyncio.to_thread` (Python 3.9+) is the correct primitive — pushes call to default ThreadPoolExecutor, frees event loop
- Sprint 1 Phase 01 proves the pattern works for `/ask/stream` retrieval. Same wrapper works for stores.
- Better long-term: connection-per-thread pool (PRAGMAs once per thread). Out of scope for Sprint 2; document as Sprint 5+ optimization.
- Three categories of blocking I/O: SQLite stores, JSON file writes (`app_config`, `model_performance_tracker`), embedding cache pickle/save. All need the same treatment.
- Routes already running as `def` (not `async def`) get FastAPI threadpool for free — only `async def` handlers need wrapping.

## Requirements

### Functional
- Every `async def` route handler that invokes a store mutation wraps the call in `await asyncio.to_thread(...)`
- Every `async def` handler that reads/writes a JSON config file wraps in `to_thread`
- No regression: store call results unchanged, exceptions still propagate

### Non-functional
- Event-loop stall < 50ms p95 under concurrent store writes (measured in Phase 05 verification)
- No new races: `to_thread` runs on threadpool — store internal locks must be reentrant or absent (verify per call site)
- Document the rule in `docs/code-standards.md`: "blocking I/O in async handlers MUST use `asyncio.to_thread`"

## Architecture

```
BEFORE (event-loop stall)
─────────────────────────
async def handler(req):
    app_config_store.set_config_atomic("k", "v")   ← blocks loop ~5ms
    model_metrics_store.record_metric(...)         ← blocks loop ~5ms
    return JSONResponse(...)

AFTER
─────
async def handler(req):
    await asyncio.to_thread(app_config_store.set_config_atomic, "k", "v")
    await asyncio.to_thread(model_metrics_store.record_metric, ...)
    return JSONResponse(...)
```

Audit table (target sites — full enumeration produced in Step 1, NOT placeholder):

> **Red Team H3 applied:** placeholder `...` removed. Step 1 must produce a complete audit artifact before any wrapping work begins. No row may be added during implementation without re-running the AST check.

| Route file | Handler | Async? | Store call sites | Action |
|---|---|---|---|---|
| `routes/api_v1.py` | `/cache/clear` | async | `try_acquire_rate_limit` (sync wrapper) | wrap |
| `routes/system_config.py` | `POST /config` | sync (def) | n/a | already threadpooled |
| `routes/models.py` | `POST /models/change` | async | `model_state_store.mark_worker_ready` | wrap |
| `routes/embedding_migration_routes.py` | many | async | `model_metrics_store`, `app_config_store` | wrap |
| `routes/ask.py` | `/ask`, `/ask/stream` | async | analytics_store.record (in finally) | wrap |

Step 1 deliverable: `reports/async-blocking-call-site-audit-tdd-sprint2-phase1.md` listing **every** `async def` in `routes/` with verdict per call site. Phase 01 cannot exit Step 1 with rows missing.

## Related Code Files

**Modify:**
- All `routes/*.py` async handlers calling sync stores
- `docs/code-standards.md` (add rule)
- (Possibly) `core/responses.py` if helpers also block

**Create:**
- `core/async_helpers.py` (NEW: `async def to_thread_safe(func, *args, **kwargs)` thin wrapper that adds correlation logging on long blocks)

**Tests (NEW):**
- `tests/test_async_routes_do_not_block_event_loop.py` (parametrized over enumerated routes)
- `tests/test_async_helper_to_thread_propagates_exceptions.py`
- `tests/test_async_audit_static_check_no_blocking_calls.py` (AST-based)

## Implementation Steps (TDD)

### Step 1 — Enumerate target call sites (audit-only)
1. Use Grep to find all `async def` in `routes/`
2. For each, list every store import / call site
3. Output: `plans/260521-1700-sprint2-data-integrity-and-async-sqlite-sweep/reports/async-blocking-call-site-audit-tdd-sprint2-phase1.md`
4. Triage: each row gets verdict `wrap` / `already-async` / `pure-cpu` / `not-applicable`

### Step 2 — Failing test: static AST check (parent-aware, import-resolution based)

> **Red Team C6 applied:** Original name-allowlist visitor had three bypasses (aliased imports, dispatch dicts, captured references) AND falsely flagged correctly-wrapped `asyncio.to_thread(store.fn, ...)` calls. List included hallucinated `_record_query_log` (zero matches in repo). Engineers would disable the test on first false-positive. Revised:

1. Build BLOCKING_FUNCS from grep output, not memory:
```bash
# Regenerate at planning time, commit alongside test
grep -rE "^(def|async def) " core/{analytics_store,app_config_store,model_metrics_store,model_state_store,shared_store}.py \
  | awk -F: '/def [^_]/ {print $NF}' | sort -u
```
2. Resolve imports per file → BLOCKING_MODULES (not BLOCKING_FUNCS):
```python
import ast, pathlib
BLOCKING_MODULES = {
    "core.analytics_store", "core.app_config_store",
    "core.model_metrics_store", "core.model_state_store",
}

def _is_to_thread_call(call: ast.Call) -> bool:
    """asyncio.to_thread / to_thread_safe transparently wraps the inner call."""
    fn = call.func
    if isinstance(fn, ast.Attribute) and fn.attr in ("to_thread", "to_thread_safe"):
        return True
    if isinstance(fn, ast.Name) and fn.id == "to_thread_safe":
        return True
    return False

def _module_of(name: str, imports: dict) -> str | None:
    """Resolve a top-level name to the source module via this file's imports."""
    return imports.get(name)

def collect_async_calls(file: pathlib.Path):
    tree = ast.parse(file.read_text(encoding="utf-8"))
    imports: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                imports[alias.asname or alias.name] = node.module
        elif isinstance(node, ast.Import):
            for alias in node.names:
                imports[alias.asname or alias.name.split(".")[0]] = alias.name
    for node in ast.walk(tree):
        if not isinstance(node, ast.AsyncFunctionDef):
            continue
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Call):
                continue
            if _is_to_thread_call(sub):
                continue  # transparent: the inner positional arg has been delegated
            fn = sub.func
            # Module-qualified attribute call: store.set_config_atomic(...)
            if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
                mod = _module_of(fn.value.id, imports)
                if mod in BLOCKING_MODULES:
                    yield (file, node.name, sub.lineno, fn.attr, mod)
            # Aliased import call: cfg(...)  where  from core.app_config_store import set_config_atomic as cfg
            elif isinstance(fn, ast.Name):
                mod = _module_of(fn.id, imports)
                if mod in BLOCKING_MODULES:
                    yield (file, node.name, sub.lineno, fn.id, mod)

def test_no_unwrapped_blocking_calls_in_async_routes():
    findings = []
    for f in pathlib.Path("routes").rglob("*.py"):
        findings.extend(list(collect_async_calls(f)))
    assert not findings, "unwrapped blocking call in async handler:\n" + "\n".join(map(str, findings))
```
3. Run → MUST fail (lists every unwrapped site by file:line:fn:module)
4. **Known limitations** (documented in test docstring): cannot detect `getattr`-based dispatch; cannot detect calls on objects returned from method chains. Phase 06 documentation lists these as gaps.
5. Hallucinated `_record_query_log` removed from any seed list — verified by grep.

### Step 3 — Wrap each site
1. For each row marked `wrap` in audit:
```python
await asyncio.to_thread(store.func, *args)
```
2. Add `import asyncio` at top of each touched file
3. Run AST test → MUST pass after each batch

### Step 4 — Failing test: helper propagates exceptions
1. `tests/test_async_helper_to_thread_propagates_exceptions.py`:
   - `to_thread_safe(lambda: 1/0)` → `ZeroDivisionError` re-raised in caller
   - `to_thread_safe(slow_func)` → returns result; logs warning if call > 100ms
2. Run → MUST fail (no helper yet)

### Step 5 — Add helper with dedicated bounded executor

> **Red Team H3 applied:** original plan used the default `asyncio.to_thread` executor sized to `min(32, cpu_count+4)` — NOT "CPU-count workers" as the Risk row claimed. Under burst load with `busy_timeout=5000ms`, default executor saturates → liveness probes queue → orchestrator restart loops. Helper now owns a dedicated bounded `ThreadPoolExecutor` for SQLite/file-IO work.

1. Create `core/async_helpers.py`:
```python
import asyncio, time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable
from core.rag_logger import rag_logger

# Dedicated executor for blocking SQLite + JSON-file I/O.
# Sized to absorb ~busy_timeout-bounded SQLite contention without starving
# FastAPI's default threadpool (which serves sync def routes).
SQLITE_IO_EXECUTOR = ThreadPoolExecutor(
    max_workers=16,
    thread_name_prefix="sqlite-io",
)

async def to_thread_safe(func: Callable, *args, _slow_warn_ms: int = 100, **kwargs) -> Any:
    """Run blocking I/O on a dedicated executor. Logs slow calls. Propagates exceptions."""
    loop = asyncio.get_running_loop()
    start = time.perf_counter()
    try:
        if kwargs:
            from functools import partial
            bound = partial(func, *args, **kwargs)
            return await loop.run_in_executor(SQLITE_IO_EXECUTOR, bound)
        return await loop.run_in_executor(SQLITE_IO_EXECUTOR, func, *args)
    finally:
        elapsed_ms = (time.perf_counter() - start) * 1000
        if elapsed_ms > _slow_warn_ms:
            rag_logger.warning("ASYNC", f"Slow blocking call: {func.__name__} {elapsed_ms:.0f}ms")
```
2. Run test → MUST pass
3. Migrate ALL handlers from raw `asyncio.to_thread(store.fn, ...)` to `to_thread_safe(store.fn, ...)` so they share the bounded executor (raw `asyncio.to_thread` continues to use default executor — would defeat the bound).
4. Add load-shedding test `tests/test_async_helper_executor_capacity.py`: spawn 64 concurrent `to_thread_safe` calls each sleeping 200ms; assert task completion histogram shows queue serialization (not 64-way parallelism), proving the bound holds.
5. Document executor sizing in `docs/code-standards.md` Step 7.

### Step 6 — Failing test: event-loop responsiveness regression
1. `tests/test_async_routes_do_not_block_event_loop.py::test_health_probe_responsive_during_concurrent_writes`
   - Fire 30 concurrent requests to a known store-writing endpoint (e.g. `/embedding/migrate/status` or simulated)
   - Concurrently poll `/api/v1/health/live` 50x at 50ms intervals
   - Assert: every probe returns < 200ms
2. Run → MUST pass after Step 3 wrapping

### Step 7 — Document the rule
1. Append to `docs/code-standards.md`:
   - Section "Async I/O rule": "every `async def` route handler that calls a store function or writes a config file MUST use `asyncio.to_thread` or `core.async_helpers.to_thread_safe`. Enforced by `tests/test_async_audit_static_check_no_blocking_calls.py`."

## Todo List

- [ ] Audit report written to reports/ — **complete enumeration, no `...` placeholders**
- [ ] AST test written (parent-aware, module-resolution based), failing
- [ ] BLOCKING_FUNCS regenerated from grep (no hallucinated names like `_record_query_log`)
- [ ] All routes/ wrapped (each batch verified by AST test)
- [ ] Helper test written, failing
- [ ] `core/async_helpers.py` created with **dedicated `SQLITE_IO_EXECUTOR(max_workers=16)`**, test passes
- [ ] Load-shedding test (`test_async_helper_executor_capacity.py`) proves bounded queue behavior
- [ ] All async handlers migrated from raw `asyncio.to_thread` → `to_thread_safe` so they share bounded executor
- [ ] Event-loop responsiveness test passes
- [ ] Code-standards doc updated (executor sizing, AST gap list)
- [ ] Full pytest passes

## Success Criteria

- ≥6 new tests
- AST test detects new unwrapped sites in CI (regression guard)
- Hand-run: 30 parallel `/embedding/migrate` calls → `/health/live` p95 < 100ms
- Audit report covers 100% of `async def` route handlers in `routes/`

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| `to_thread` overhead on hot path | Medium | Medium | Helper measures + warns; if regression > 5%, batch calls |
| AST test brittleness (renamed function / new alias style) | Medium | Low | Module-resolution based check (Step 2) catches imports; documented bypass list (`getattr` dispatch) covered by runtime checks in Phase 05 stress |
| Threadpool starvation under high concurrency | Medium | High | **Dedicated `SQLITE_IO_EXECUTOR(max_workers=16)`** isolates SQLite I/O from FastAPI's default pool (default `min(32, cpu+4)` was UNDER-claim). Step 5 adds load-shedding test. Document upper bound in `docs/code-standards.md`. |
| Hidden re-entrancy: store function spawns sync FastAPI sub-call | Low | Medium | Phase 05 smoke covers full path |

## Security Considerations

- No new attack surface; this is internal correctness
- Slow-call warning logs do NOT include arguments (PII-safe)

## Next Steps

- Phase 02-04 run in parallel (different files)
- Phase 05 verifies under load
