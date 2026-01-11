# Planner Report: RAG Performance Optimization

**Date:** 2026-01-11 23:41
**Planner ID:** a18ebaf
**Status:** COMPLETED

---

## Summary

Created comprehensive implementation plan for RAG performance optimization targeting **<15s response time** on CPU-only environment.

### Current State
- Total response: **133.39s**
- LLM generation: **126.98s (95%)**
- Tokens/second: **4.7 TPS**

### Target State
- P50 response: **<15s**
- Cached response: **<2s**
- Tokens/second: **>10 TPS**

---

## Plan Created

**Location:** `d:\NCKH_2025\rag_vi_cpu_full\plans\260111-2341-rag-performance-optimization\`

### Files Generated

| File | Size | Description |
|------|------|-------------|
| `plan.md` | 5.6KB | Overview with YAML frontmatter, architecture diagram |
| `phase-01-config-tuning.md` | 5.5KB | Config changes, before/after, rollback plan |
| `phase-02-model-optimization.md` | 10.4KB | Model benchmarking, llama.cpp tuning, reranker preload |
| `phase-03-caching-layer.md` | 22.7KB | Complete cache implementation with code |

---

## Phase Summary

| Phase | Effort | Impact | Cumulative |
|-------|--------|--------|------------|
| 1: Config Tuning | 1-2h | 133s → 65-70s | ~50% faster |
| 2: Model Optimization | 2-4h | 70s → 20-25s | ~85% faster |
| 3: Caching Layer | 4-6h | Avg <15s | ~95% faster |

**Total Effort:** 8-12 hours

---

## Key Changes by Phase

### Phase 1: Config Tuning
- `hybrid_alpha`: 0.9 → 0.7
- `bm25_boost`: 0.7 → 1.0
- `hybrid_pool`: 60 → 30
- `top_k_default`: 10 → 3
- `max_tokens`: 1200 → 600
- `max_context_tokens`: 12000 → 6000

### Phase 2: Model Optimization
- Benchmark: Qwen2.5-3B, Vistral-7B, Phi-3-mini
- llama.cpp: n_ctx=4096, n_batch=512
- Preload reranker at startup

### Phase 3: Caching Layer
- ExactQueryCache (TTLCache, 24h TTL)
- SemanticCache (FAISS, threshold 0.92)
- KB version-based invalidation
- /api/v1/cache/stats endpoint

---

## Files to Modify

### Existing
- `app_config.json` - retrieval/LLM parameters
- `routes/ask.py` - cache middleware, max_tokens
- `index_and_run.py` - reranker preload, context limit
- `core/config_values.py` - cache config schema
- `routes/state.py` - KB version tracking

### New
- `core/cache.py` - cache implementation
- `scripts/benchmark_models.py` - model benchmarking
- `tests/test_cache.py` - cache unit tests

---

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| Quality drop (smaller model) | High | A/B testing, fallback |
| Stale cache | Medium | KB version invalidation |
| Memory pressure | Medium | LRU eviction, limits |

---

## Success Criteria

1. P50 response time <15s on CPU
2. Cache hit rate >30% after warmup
3. Answer quality ≥90% of baseline
4. All 156 existing tests pass
5. Cache memory <500MB

---

## Research References

- `plans/reports/debugger-260111-2308-rag-performance-analysis.md`
- `plans/reports/brainstorm-260111-2329-rag-performance-optimization.md`

---

## Next Steps

1. Review plan with stakeholders
2. Start Phase 1 (config tuning) - quick wins
3. Download candidate models for Phase 2
4. Implement caching layer in Phase 3

---

## Unresolved Questions

1. Memory budget for cache on production server?
2. Acceptable quality threshold for 3B model?
3. Multi-user cache sharing needs (Redis)?
4. GPU availability in future?

---

**Report Generated:** 2026-01-11 23:48
**Planner:** Antigravity (claude-opus-4-5-thinking)
