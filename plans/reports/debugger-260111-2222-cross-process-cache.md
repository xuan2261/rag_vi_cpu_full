# Cross-Process Cache Investigation Report

**ID:** debugger-260111-2222-cross-process-cache
**Date:** 2026-01-11 22:22
**Status:** Root Cause Identified

## Executive Summary

Models pre-loaded at startup are NOT available during requests because **Uvicorn reimports the module**, creating fresh global variables. The pre-loaded cache exists in `__main__` context, but requests run in `index_and_run` module context.

## Root Cause Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                    STARTUP PHASE (Process 1)                        │
├─────────────────────────────────────────────────────────────────────┤
│  python index_and_run.py                                            │
│     │                                                               │
│     ├─ Module loaded as __main__                                    │
│     │     _llm_cache = None  (line 277)                            │
│     │     _emb_cache = None  (line 278)                            │
│     │                                                               │
│     ├─ preload_models() called (line 1463)                         │
│     │     load_llm() → _llm_cache = <Llama object>  ✓              │
│     │     load_emb() → _emb_cache = <SentenceTransformer>  ✓       │
│     │                                                               │
│     └─ uvicorn.run("index_and_run:app", ...)  (line 1472)          │
│           │                                                         │
│           │  ⚠️ CRITICAL: Uvicorn reimports module!                │
│           ▼                                                         │
├─────────────────────────────────────────────────────────────────────┤
│                    UVICORN WORKER CONTEXT                           │
├─────────────────────────────────────────────────────────────────────┤
│  Uvicorn imports "index_and_run" as MODULE (not __main__)          │
│     │                                                               │
│     ├─ Module-level code re-executes:                              │
│     │     _llm_cache = None  ← RESET!                              │
│     │     _emb_cache = None  ← RESET!                              │
│     │     app_config = get_app_config()  ← Double init!            │
│     │     init_app_state(...)  ← Registers load_llm/load_emb       │
│     │                                                               │
│     └─ App ready to serve requests                                  │
│           BUT: Cache is empty, models will reload on first request │
└─────────────────────────────────────────────────────────────────────┘
```

## Technical Evidence

### 1. Uvicorn String Import Pattern (Line 1472)

```python
# index_and_run.py:1472
uvicorn.run("index_and_run:app", host=args.host, port=args.port, reload=False)
```

**Problem:** Using string `"index_and_run:app"` instead of `app` object directly causes Uvicorn to:
1. Import the module fresh via `importlib`
2. Access the `app` attribute from the newly imported module
3. This creates NEW global variables separate from `__main__` context

### 2. Global Cache Variables (Lines 277-280)

```python
# index_and_run.py:277-280
_llm_cache = None
_emb_cache = None
_index_cache = {}
_cache_lock = threading.Lock()
```

These globals exist in TWO separate namespaces after Uvicorn starts:
- `__main__._llm_cache` → Contains pre-loaded model
- `index_and_run._llm_cache` → None (fresh import)

### 3. Log Evidence Correlation

```
22:11:55,102 [PRELOAD] LLM model pre-loaded successfully    ← In __main__ context
22:11:56,559 [STARTUP] Starting Uvicorn server              ← Triggers reimport
22:11:56,608 [INIT] App Config Manager initialized          ← Second init in module context
22:12:10,816 [MODEL] Đang tải LLM model...                  ← Request uses module context (cache=None)
22:13:59,407 [ASK_STREAM] Request 2...                      ← Uses module cache (now populated)
```

### 4. AppState Pattern Doesn't Help

```python
# routes/state.py:148-151
def get_llm(self, model_path=None):
    if self._llm_loader:
        return self._llm_loader(model_path)  # Calls load_llm()
```

AppState stores REFERENCE to `load_llm` function, which accesses `_llm_cache` global. But after reimport, `load_llm` in module context sees the NEW (empty) `_llm_cache`.

## Code Flow During First Request

```
Request → routes/ask.py:418
    │
    └─ state.get_llm()  (state.py:148)
         │
         └─ self._llm_loader()  → load_llm()  (index_and_run.py:346)
              │
              └─ if _llm_cache is None:  ← TRUE (module context cache is None)
                   │
                   └─ Load model from disk (60+ seconds)
```

## Recommended Fixes (Priority Order)

### Fix 1: Use App Object Directly (RECOMMENDED)

```python
# Before (line 1472):
uvicorn.run("index_and_run:app", host=args.host, port=args.port, reload=False)

# After:
uvicorn.run(app, host=args.host, port=args.port, reload=False)
```

**Pros:** No reimport, pre-loaded cache persists
**Cons:** None - this is the standard pattern for production

### Fix 2: Use Lifespan Event (Alternative)

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: pre-load models
    preload_models()
    yield
    # Shutdown: cleanup

app = FastAPI(title="RAG VI CPU v6.3", lifespan=lifespan)
```

**Pros:** Modern FastAPI pattern, works with any Uvicorn invocation
**Cons:** Requires refactoring startup logic

### Fix 3: Singleton with Module-Level Check

```python
# At module level, after cache definition:
def _ensure_preloaded():
    global _llm_cache, _emb_cache
    if _llm_cache is None:
        # Only called once per process
        preload_models()

# Call at module level (will run on reimport too)
if not os.environ.get("SKIP_PRELOAD"):
    _ensure_preloaded()
```

**Pros:** Works regardless of import pattern
**Cons:** Adds complexity, delays module import

## Summary Table

| Aspect | Value |
|--------|-------|
| Root Cause | Uvicorn string import causes module reimport |
| Cache Location | `index_and_run.py:277-278` |
| Uvicorn Call | `index_and_run.py:1472` |
| Impact | First request incurs 60+ second model load |
| Recommended Fix | Use `app` object instead of string in `uvicorn.run()` |
| Effort | 1 line change |

## Unresolved Questions

1. Is there a reason the string pattern was used originally? (e.g., for reload support in dev)
2. Should we also add lifespan events for future-proofing?
3. Are there other globals affected by this reimport issue?
