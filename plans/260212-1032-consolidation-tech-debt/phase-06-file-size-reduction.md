# Phase 6: File Size Reduction

**Priority:** MEDIUM | **Effort:** 6-8h | **Status:** pending
**Deps:** After Phase 5 (tests protect refactoring)

---

## Overview

Tách các files > 400 LOC thành modules nhỏ hơn. Code standards yêu cầu < 200 LOC, nhưng thực tế target < 400 LOC cho phase này (progressive reduction).

## Files to Split

### Tier 1: > 500 LOC (Split Required)

| File | LOC | Split Plan |
|------|-----|------------|
| `core/rag_debugger.py` | 619 | → `rag_debugger.py` (core logic) + `debug_session.py` (session mgmt) |
| `core/kb_manager.py` | 594 | → `kb_manager.py` (CRUD) + `kb_metadata.py` (metadata/quality) |
| `core/cache.py` | 541 | → `cache.py` (exact+semantic) + `cache_embedding.py` (embedding+rerank) |
| `routes/ask.py` | 625 | Already split streaming → further split validation logic |
| `routes/api_v1.py` | 526 | → `api_v1.py` (health/metrics) + `api_v1_kb.py` (KB endpoints) |

### Tier 2: 400-500 LOC (Optional Split)

| File | LOC | Action |
|------|-----|--------|
| `core/model_performance_tracker.py` | 472 | Consider splitting tracking vs reporting |
| `core/legal_graph.py` | 473 | Keep - complex domain logic, hard to split |
| `routes/knowledge_base.py` | 474 | Keep - cohesive CRUD for KBs |
| `routes/debug.py` | 455 | Keep - cohesive debug endpoints |
| `core/rag_context.py` | 427 | Keep - DI container, needs to be one class |
| `core/pipeline_executor.py` | 412 | Keep - recently extracted, cohesive |
| `routes/state.py` | 414 | Keep - state bridge, single class |

---

## Task 6.1: Split `core/rag_debugger.py` (619 → ~300 + ~320)

### Current structure
```
RAGDebugger class:
  - Config & breakpoints (~90 LOC)
  - Session management: start/end/save (~150 LOC)
  - Breakpoint execution (~100 LOC)
  - Trace/summary generation (~120 LOC)
  - Utility methods (~80 LOC)
  - Decorators (~80 LOC)
```

### Split plan
```
core/rag_debugger.py (~300 LOC)
  - RAGDebugger class (config, breakpoints, breakpoint execution)
  - _safe_eval_condition() (from Phase 1)
  - debug_step() decorator
  - Singleton: get_rag_debugger()

core/debug_session.py (~320 LOC) [NEW]
  - DebugBreakpoint dataclass
  - DebugTrace dataclass
  - DebugSession dataclass
  - Session management methods (start, end, save, load)
  - Summary generation
  - History management
```

### Import update
```python
# Other files import from same path - use __init__ re-export
# core/__init__.py:
from core.rag_debugger import RAGDebugger, get_rag_debugger
```

---

## Task 6.2: Split `core/kb_manager.py` (594 → ~350 + ~250)

### Split plan
```
core/kb_manager.py (~350 LOC)
  - KBManager class (CRUD operations)
  - list_kbs(), get_kb(), create_kb(), delete_kb()
  - Document operations
  - Singleton accessor

core/kb_metadata.py (~250 LOC) [NEW]
  - Metadata management
  - Quality metrics calculation
  - KB statistics
  - Index info helpers
```

---

## Task 6.3: Split `core/cache.py` (541 → ~300 + ~250)

### Split plan
```
core/cache.py (~300 LOC)
  - RAGCache class (main cache interface)
  - ExactCache (LRU + TTL)
  - SemanticCache
  - get_cache() singleton
  - Cache stats

core/cache_model.py (~250 LOC) [NEW]
  - EmbeddingCache (LRU for embeddings)
  - RerankCache (LRU for rerank scores)
  - Cache key generation utilities
```

---

## Task 6.4: Split `routes/api_v1.py` (526 → ~300 + ~230)

### Split plan
```
routes/api_v1.py (~300 LOC)
  - Health check endpoints (/health, /health/live, /health/ready)
  - Metrics endpoints (/metrics, /metrics/json)
  - Status endpoint (/status)
  - Info endpoint (/info)
  - Dashboard summary

routes/api_v1_knowledge_base.py (~230 LOC) [NEW]
  - KB list endpoint (/knowledge-bases)
  - KB detail endpoint (/knowledge-bases/{name})
  - KB documents endpoint (/knowledge-bases/{name}/documents)
  - Cache management endpoints
```

---

## Backward Compatibility Strategy

Mỗi file split phải đảm bảo:

1. **Re-export từ file gốc** (nếu classes/functions được import trực tiếp):
```python
# core/cache.py - keep re-exports
from core.cache_model import EmbeddingCache, RerankCache
```

2. **Grep for all callers** trước khi split:
```bash
grep -rn "from core.cache import" --include="*.py"
grep -rn "from core.kb_manager import" --include="*.py"
```

3. **Run tests** sau mỗi split.

---

## Verification

```bash
# 1. Check no files > 500 LOC in core/ and routes/
find core/ routes/ -name "*.py" -exec wc -l {} + | sort -rn | head -20

# 2. Verify no broken imports
python -c "from core.rag_debugger import RAGDebugger; print('OK')"
python -c "from core.kb_manager import KBManager; print('OK')"
python -c "from core.cache import get_cache; print('OK')"

# 3. Run all tests
pytest tests/ -v

# 4. Start server
python index_and_run.py --help
```

## Todo

- [ ] Split `core/rag_debugger.py` → `rag_debugger.py` + `debug_session.py`
- [ ] Split `core/kb_manager.py` → `kb_manager.py` + `kb_metadata.py`
- [ ] Split `core/cache.py` → `cache.py` + `cache_model.py`
- [ ] Split `routes/api_v1.py` → `api_v1.py` + `api_v1_knowledge_base.py`
- [ ] Add re-exports for backward compatibility
- [ ] Run `pytest tests/ -v` after each split
- [ ] Verify no files > 500 LOC via `wc -l`
- [ ] Verify server starts without import errors
