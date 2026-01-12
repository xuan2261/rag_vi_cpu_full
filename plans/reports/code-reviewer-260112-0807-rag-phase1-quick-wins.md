# Code Review: RAG Pipeline Phase 1 Quick Wins

**Date:** 2026-01-12 08:07
**Reviewer:** code-reviewer
**Scope:** Phase 1 optimization changes

## Summary

| Metric | Value |
|--------|-------|
| Files reviewed | 2 (`core/config_values.py`, `core/search.py`) |
| Lines changed | ~25 |
| Tests | 201/201 passed |
| **Score** | **8/10** |

## Changes Analyzed

| Config | Old | New | Purpose |
|--------|-----|-----|---------|
| HYBRID_ALPHA | 0.9 | 0.75 | Better BM25 weight for legal docs |
| BM25_BOOST | 0.7 | 1.0 | Full keyword matching |
| HYBRID_POOL | 60 | 40 | Reduced pool, faster retrieval |
| CACHE_SEMANTIC_THRESHOLD | 0.92 | 0.88 | More cache hits |
| MAX_CONTEXT_TOKENS | 12000 | 6144 | 50% context reduction |

## Critical Issues

**None**

## Warnings (Medium Priority)

### 1. Config Value Drift - Multiple Sources

**Issue:** `HYBRID_ALPHA`, `BM25_BOOST`, `HYBRID_POOL` defined in 3 places with different defaults:

| Location | HYBRID_ALPHA | BM25_BOOST | HYBRID_POOL |
|----------|--------------|------------|-------------|
| `core/config_values.py` | 0.75 | 1.0 | 40 |
| `index_and_run.py` (L194-196) | 0.9 | 0.7 | 60 |
| `utils/config_manager.py` (L181-183) | 0.9 | 0.7 | 60 |

**Risk:** `index_and_run.py` uses its own module-level constants, NOT `RAGConfig`. New optimized values may not apply.

**Recommendation:** Refactor `index_and_run.py` to use `get_config()` instead of module-level constants.

### 2. CACHE_SEMANTIC_THRESHOLD Not Wired

**Issue:** `CACHE_SEMANTIC_THRESHOLD` added to `RAGConfig` (0.88) but `get_cache()` in `core/cache.py` uses hardcoded default (0.92).

```python
# core/cache.py L61
semantic_threshold: float = 0.92,  # <-- hardcoded, ignores config
```

**Impact:** Cache threshold change has NO effect - semantic cache still uses 0.92.

**Fix:** Pass config value when initializing cache:
```python
config = get_config()
cache = get_cache(
    semantic_threshold=config.CACHE_SEMANTIC_THRESHOLD,
    ...
)
```

### 3. MAX_CONTEXT_TOKENS Also Duplicated

**Issue:** `utils/config_manager.py` L191 has `MAX_CONTEXT_TOKENS = 12000` (old value).

**Impact:** Code using `Config.Retrieval.MAX_CONTEXT_TOKENS` gets old value.

## Suggestions (Low Priority)

1. **Consolidate config sources** - Single source of truth for all RAG parameters
2. **Add validation** - Ensure HYBRID_ALPHA in [0,1], BM25_BOOST >= 0
3. **Document rationale** - Add comments explaining why 0.75/1.0/40 are optimal for Vietnamese legal docs

## Positive Observations

1. Clean singleton pattern in `RAGConfig`
2. Safe type conversion with `_safe_float()`, `_safe_int()`
3. Environment variable override support preserved
4. `format_context_with_token_limit()` correctly uses `getattr()` with fallback
5. All 201 tests passing

## Security Assessment

- No OWASP Top 10 violations
- No injection vectors
- No sensitive data exposure
- Environment variable handling is safe

## Performance Assessment

- Reduced HYBRID_POOL (60->40) improves retrieval speed
- Lower MAX_CONTEXT_TOKENS (12000->6144) reduces LLM latency
- Higher BM25_BOOST improves keyword matching for legal terminology

## Backwards Compatibility

- All changes use environment variables with defaults
- Existing `.env` overrides still work
- No breaking API changes

## Recommended Actions

| Priority | Action |
|----------|--------|
| HIGH | Wire `CACHE_SEMANTIC_THRESHOLD` to `get_cache()` |
| HIGH | Update `index_and_run.py` to use `get_config()` for hybrid search params |
| MEDIUM | Sync `utils/config_manager.py` defaults with `core/config_values.py` |
| LOW | Consider deprecating `utils/config_manager.py` in favor of `RAGConfig` |

## Unresolved Questions

1. Is `index_and_run.py` the primary entry point or are other modules using `utils/config_manager.py`?
2. Should old config sources be deprecated or maintained for backwards compatibility?
