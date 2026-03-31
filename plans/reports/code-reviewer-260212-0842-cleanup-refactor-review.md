# Code Review: Cleanup & Refactor (Phase 1-3)

**Date:** 2026-02-12 | **Reviewer:** code-reviewer | **Commit:** 4ce814a (HEAD)

## Scope

| File | LOC | Status |
|------|-----|--------|
| `index_and_run.py` | 492 | Refactored (1634 -> 492) |
| `core/model_initializer.py` | 292 | New |
| `core/pipeline_executor.py` | 417 | New |
| `core/app_factory.py` | 86 | New |
| `routes/ask.py` | 626 | Refactored (1340 -> 626) |
| `routes/ask_streaming_handler.py` | 323 | New |
| `.gitignore` | 63 | Updated |

**Total diff:** -6268 / +1079 lines across 27 files. Net reduction: ~5189 LOC.

## Overall Assessment

Refactoring is **well-executed**. Module boundaries are clean, dependency injection via `AppState` avoids circular imports, and the split points are logical. Compilation passes on all 6 files. 308/311 tests pass (2 pre-existing failures). No behavioral regressions detected.

---

## Critical Issues

None found.

---

## High Priority

### H1. Dead code: `ModelChangeReq` in `index_and_run.py` (line 392-395)

Pydantic model defined but no endpoint references it. No other file imports from `index_and_run`. The `BaseModel` import (line 25) exists solely for this dead class.

```python
# Lines 392-395 - unused, safe to remove
class ModelChangeReq(BaseModel):
    model_config = {"protected_namespaces": ()}
    model_type: str
    model_path: str
```

**Impact:** Dead code confuses maintainers. Also makes the `BaseModel` import unnecessary.

### H2. Dead code: `multi_hop_context()` in `core/pipeline_executor.py` (line 399-416)

This wrapper passes `load_index_fn=None`, making it non-functional. The actual working version is `_multi_hop_context_with_index()` in `index_and_run.py` (line 328-339), which is what gets injected into `AppState`. This function is never called.

```python
# pipeline_executor.py:399-416 - dead wrapper, never used
def multi_hop_context(q, kb, emb_model, llm, top_k=5, session_id=None):
    ...
    return core_multi_hop_context(
        ...
        load_index_fn=None,  # Will be set via AppState  <-- broken if ever called
        ...
    )
```

**Impact:** If someone accidentally calls this instead of the AppState version, `load_index_fn=None` causes `TypeError` at runtime.

### H3. Unused imports in `core/pipeline_executor.py`

| Import | Line | Used? |
|--------|------|-------|
| `EDU_EXPANSIONS` | 13 | No - only used internally by `expand_query()` |
| `ROLE_EXPANSIONS` | 14 | No - only used internally by `detect_role_from_query()` |
| `filter_context_by_query_intent` | 11 | No - routers get it from `AppState`, not this module |
| `crag_lite_pipeline` | 25 | No - never referenced in any function |

**Impact:** Increases import time, causes unnecessary coupling, confuses readers.

### H4. Unused imports in `core/app_factory.py` `register_routers()`

```python
# Line 42-47: init_kb_dependencies, init_model_dirs, init_system_dependencies
# are imported but never used within register_routers()
from routes import (
    ask_router,
    init_kb_dependencies,   # <-- unused
    init_model_dirs,        # <-- unused
    init_system_dependencies,  # <-- unused
)
```

These are called in `index_and_run.py` before `register_routers()` is invoked. The imports here serve no purpose.

---

## Medium Priority

### M1. Mid-file import: `import threading` at `index_and_run.py:143`

`threading` is imported mid-file (after function definitions). Should be at top with other imports for consistency.

### M2. Parameter naming collision in `ask_streaming_handler.py`

```python
def create_streaming_response_generator(
    ...
    sys: str,           # <-- shadows Python builtin `sys`
    ...
)
```

Parameter named `sys` shadows the `sys` builtin. While `sys` module is not used in this file, this is a code smell. Consider renaming to `system_prompt` or `sys_prompt`.

### M3. Suppressed unused params in streaming handler (line 37)

```python
_ = emb_model, index, chunks, bm25, q
```

These 5 parameters are passed but immediately discarded. Better to either:
- Remove them from the signature and call site
- Document why they're reserved for future use

### M4. Double `get_config()` calls in `load_llm()` (`model_initializer.py`)

```python
# Line 89
cfg = get_config()
LLM_MODELS_DIR = cfg.LLM_MODELS_DIR

# Line 99 - redundant, cfg already available
config = get_config()
n_batch = config.LLM_N_BATCH
```

Two separate `get_config()` calls within the same lock block. Should reuse `cfg`.

---

## Low Priority

### L1. `.gitignore` entry `_archive/` (line 63)

Correctly added to exclude archived dead files from git tracking.

### L2. Verbose logging in `app_factory.py`

7 log statements for mounting 2 static directories is excessive. Consider reducing to 2 (one per mount).

---

## Import Correctness

| Check | Result |
|-------|--------|
| Circular imports | None detected |
| External consumers of `index_and_run` | None (safe) |
| Test imports from `routes.ask` | `AskReq` still exported, 23 test references intact |
| `routes/__init__.py` exports | Correct: `ask_router`, `init_*` functions |
| Compilation check (all 6 files) | All pass `py_compile` |

## Behavior Preservation

| Check | Result |
|-------|--------|
| `/ask` endpoint logic | Preserved via `_do_retrieval()` + `_build_prompts()` helpers |
| `/ask/stream` endpoint logic | Preserved; streaming generator extracted cleanly |
| Model caching (LLM/EMB/Reranker) | Thread-safe double-checked locking preserved in `model_initializer.py` |
| Index caching (`_index_cache`) | Remains in `index_and_run.py` with `_cache_lock` |
| Session management endpoints | Unchanged in `ask.py` |
| Intent classification endpoints | Unchanged in `ask.py` |
| Response validation + retry | Preserved in `ask_streaming_handler.py` (lines 122-203) |
| Canonical answer short-circuit | Preserved in both sync and stream paths |
| Conversation memory integration | Preserved in both paths |
| Upload endpoint | Moved to `app_factory.py` - functionally identical |

## Thread Safety

| Component | Pattern | Correct? |
|-----------|---------|----------|
| `_llm_cache` | Double-checked locking with `_cache_lock` | Yes |
| `_emb_cache` | Double-checked locking with `_cache_lock` | Yes |
| `_reranker_cache` | Simple None check (singleton) | Acceptable - loaded once |
| `_index_cache` | Double-checked locking with `_cache_lock` | Yes |
| `AppState` singleton | `__new__` override + `_initialized` flag | Yes |

## Positive Observations

1. **Excellent LOC reduction**: 1634 -> 492 for entry point, 1340 -> 626 for ask.py
2. **Clean module boundaries**: model loading / pipeline execution / app factory are well-separated concerns
3. **No new dependencies** added
4. **Dependency injection via AppState** avoids import coupling between modules
5. **Root directory cleanup**: 15 -> 6 Python files, dead tools removed
6. **`.gitignore` properly updated** with `_archive/` and test artifacts

## Recommended Actions

1. **[H1-H4]** Remove dead code and unused imports in `pipeline_executor.py`, `app_factory.py`, `index_and_run.py`
2. **[M2]** Rename `sys` parameter to `sys_prompt` in streaming handler
3. **[M3]** Remove unused parameters from `create_streaming_response_generator` or add docstring explaining future use
4. **[M4]** Consolidate duplicate `get_config()` calls in `load_llm()`

## Metrics

| Metric | Value |
|--------|-------|
| Files reviewed | 7 |
| Total LOC reviewed | ~2236 |
| Compilation | 6/6 pass |
| Tests | 308 pass / 2 fail (pre-existing) / 1 skip |
| Dead code items | 4 (H1-H4) |
| Unused imports | 7 total across 2 files |
| Security issues | 0 new (upload path traversal is pre-existing) |
| Breaking changes | 0 |

## Unresolved Questions

1. Is `ModelChangeReq` used by any external client (e.g. frontend JS calling a removed endpoint)? If yes, there may be a missing endpoint that should be in `routes/models.py`.
2. Are the 5 suppressed params in `create_streaming_response_generator` planned for future use, or were they just carried over during extraction?
