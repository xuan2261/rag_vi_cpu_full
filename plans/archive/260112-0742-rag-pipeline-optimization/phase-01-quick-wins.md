# Phase 1: Quick Wins (Config Tuning)

## Context
- **Parent Plan**: [plan.md](plan.md)
- **Dependencies**: None
- **Effort**: 2 hours
- **Priority**: P1
- **Status**: completed (2026-01-12)

## Overview
Tune configuration parameters to reduce context size, improve retrieval precision, and optimize search weights. Zero code logic changes, config-only.

## Key Insights (from research)
- Current context: 12,447 tokens (excessive for simple queries)
- HYBRID_ALPHA=0.9 too semantic-heavy for legal docs
- BM25_BOOST=0.7 underutilizes keyword matching
- Pool size 60 may be overkill

## Requirements
1. Reduce top_k from 5 to 3 for final context
2. Set max_context_tokens = 6144 (50% reduction)
3. Tune alpha=0.75, bm25_boost=1.0
4. Reduce pool size from 60 to 40

## Related Code Files

### `core/config_values.py` (L57-100)
```python
# Current values to change:
self.HYBRID_ALPHA = self._safe_float("HYBRID_ALPHA", 0.9)      # L66 -> 0.75
self.BM25_BOOST = self._safe_float("BM25_BOOST", 0.7)          # L67 -> 1.0
self.HYBRID_POOL = self._safe_int("HYBRID_POOL", 60)           # L68 -> 40
self.TOP_K_DEFAULT = self._safe_int("TOP_K_DEFAULT", 5)        # L100 -> 3
```

### `core/search.py` (L10-12)
```python
# Add new config:
def format_context_with_token_limit(
    items: List[Dict], max_tokens: int = 12000, ...  # L11 -> 6144
```

### `index_and_run.py` (L766-779)
```python
# hybrid_search defaults:
def hybrid_search(..., top_k=5, pool=None, alpha=None, bm25_boost=None, ...):
    if pool is None:
        pool = HYBRID_POOL  # Will use new default 40
```

## Implementation Steps

### Step 1: Update RAGConfig defaults
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/config_values.py`

```python
# Line 66-68: Update hybrid search config
self.HYBRID_ALPHA = self._safe_float("HYBRID_ALPHA", 0.75)    # was 0.9
self.BM25_BOOST = self._safe_float("BM25_BOOST", 1.0)         # was 0.7
self.HYBRID_POOL = self._safe_int("HYBRID_POOL", 40)          # was 60

# Line 100: Update default top_k
self.TOP_K_DEFAULT = self._safe_int("TOP_K_DEFAULT", 3)       # was 5

# Add new config after L92:
self.MAX_CONTEXT_TOKENS = self._safe_int("MAX_CONTEXT_TOKENS", 6144)
```

### Step 2: Use MAX_CONTEXT_TOKENS in search.py
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/search.py`

```python
# Line 10-12: Import config and use it
from .config_values import get_config

def format_context_with_token_limit(
    items: List[Dict], max_tokens: int = None, logger=None
) -> str:
    if max_tokens is None:
        config = get_config()
        max_tokens = getattr(config, 'MAX_CONTEXT_TOKENS', 6144)
    # ... rest unchanged
```

### Step 3: Update .env.example with new defaults
**File**: `d:/NCKH_2025/rag_vi_cpu_full/.env.example`

```bash
# Hybrid Search (optimized)
HYBRID_ALPHA=0.75
BM25_BOOST=1.0
HYBRID_POOL=40
TOP_K_DEFAULT=3
MAX_CONTEXT_TOKENS=6144
```

## Success Criteria
- [x] Config values updated in config_values.py
- [x] MAX_CONTEXT_TOKENS used in format_context_with_token_limit
- [x] All existing tests pass (201/201)
- [ ] Response time reduced by ~20-30% (pending benchmark)
- [ ] Context size reduced to ~6000 tokens (pending benchmark)

## Completion Summary (2026-01-12)

### Changes Made
| Parameter | Before | After |
|-----------|--------|-------|
| HYBRID_ALPHA | 0.9 | 0.75 (with [0,1] validation) |
| BM25_BOOST | 0.7 | 1.0 |
| HYBRID_POOL | 60 | 40 |
| CACHE_SEMANTIC_THRESHOLD | 0.92 | 0.88 |
| MAX_CONTEXT_TOKENS | 12000 | 6144 |
| TOP_K_DEFAULT | 5 | 5 (kept per user decision) |

### Files Modified
- `core/config_values.py` - Updated defaults
- `core/search.py` - Uses MAX_CONTEXT_TOKENS from config
- `core/cache.py` - Uses config values via get_config()
- `utils/config_manager.py` - Synced config sources

### Test Results
- **201/201 tests passed**

## Validation Commands
```bash
# Run tests
pytest tests/ -v

# Benchmark single query
python -c "
from index_and_run import load_emb, load_index, hybrid_search
emb = load_emb()
idx, chunks, bm25 = load_index('default')
import time
t0 = time.perf_counter()
results = hybrid_search('điều kiện giảng viên', idx, bm25, chunks, emb, top_k=3)
print(f'Time: {time.perf_counter()-t0:.2f}s, Results: {len(results)}')
"
```

## Risk Assessment
- **Risk Level**: Low
- **Rollback**: Revert config values to original
- **Side Effects**: Fewer context passages may reduce answer completeness
- **Mitigation**: A/B test with 50 sample queries before deploy

## Unresolved Questions
1. Optimal alpha value for Vietnamese legal docs - needs empirical testing
2. Whether top_k=3 sufficient for complex multi-hop queries
