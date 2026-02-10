---
title: "RAG Performance Optimization"
description: "Optimize RAG response time from 133s to <15s on CPU-only environment"
status: pending
priority: P1
effort: 8-12h
branch: master
tags: [performance, rag, optimization, caching, llm]
created: 2026-01-11
---

# RAG Performance Optimization Plan

## Executive Summary

Optimize RAG system response time from **133.39s → <15s** on CPU-only hardware through config tuning, model optimization, and caching layer implementation.

### Current Baseline
| Metric | Value | % Total |
|--------|-------|---------|
| Total Response | 133.39s | 100% |
| LLM Generation | 126.98s | **95%** |
| Reranking | 6.00s | 4.5% |
| Retrieval | 0.40s | 0.3% |
| Tokens/Second | 4.7 TPS | - |

### Target Metrics
| Metric | Target | Stretch |
|--------|--------|---------|
| P50 Response | <15s | <10s |
| Cached Response | <2s | <1s |
| Tokens/Second | >10 TPS | >15 TPS |

---

## Root Cause Analysis

1. **7B model on CPU** - Too large for fast inference (4.7 TPS)
2. **Long context** - 14,430 chars input overwhelming LLM
3. **Too many passages** - 10 reranked, 5 in context
4. **No caching** - Every query processed fully
5. **Reranker lazy loading** - 1.1s cold start per session

---

## Solution Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     OPTIMIZATION LAYERS                      │
├─────────────────────────────────────────────────────────────┤
│  Phase 1: Config Tuning (1-2h)                              │
│  ├── Reduce top_k: 10 → 3                                   │
│  ├── Reduce hybrid_pool: 60 → 30                            │
│  ├── Reduce max_tokens: 1200 → 600                          │
│  └── Tune fusion_alpha: 0.9 → 0.7                           │
├─────────────────────────────────────────────────────────────┤
│  Phase 2: Model Optimization (2-4h)                         │
│  ├── Benchmark: Qwen2.5-3B, Vistral-7B, Phi-3-mini          │
│  ├── Optimize llama.cpp: n_ctx=4096, n_batch=512            │
│  └── Preload reranker at startup                            │
├─────────────────────────────────────────────────────────────┤
│  Phase 3: Caching Layer (4-6h)                              │
│  ├── ExactQueryCache (TTLCache, 24h TTL)                    │
│  ├── SemanticCache (FAISS, threshold 0.92)                  │
│  └── KB version invalidation                                │
└─────────────────────────────────────────────────────────────┘
```

---

## Phase Overview

| Phase | Effort | Expected Impact | Cumulative |
|-------|--------|-----------------|------------|
| Phase 1: Config Tuning | 1-2h | 133s → 65-70s | ~50% faster |
| Phase 2: Model Optimization | 2-4h | 70s → 20-25s | ~85% faster |
| Phase 3: Caching Layer | 4-6h | 25s → <15s (avg <5s cached) | ~95% faster |

---

## Files to Modify

### Existing Files
| File | Changes |
|------|---------|
| `app_config.json` | Update retrieval/LLM parameters |
| `index_and_run.py` | Preload reranker, update defaults |
| `routes/ask.py` | Add cache middleware |
| `core/config_values.py` | Add cache config schema |

### New Files
| File | Purpose |
|------|---------|
| `core/cache.py` | Cache implementation |
| `scripts/benchmark_models.py` | Model benchmarking |
| `tests/test_cache.py` | Cache unit tests |

---

## Success Criteria

1. **Performance**: P50 response time <15s on CPU
2. **Cache Hit Rate**: >30% after warm-up
3. **Quality**: Answer quality ≥90% of baseline
4. **Stability**: All 156 existing tests pass
5. **Memory**: Cache uses <500MB RAM

---

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| Quality drop with smaller model | High | A/B testing, fallback to 7B |
| Stale cache responses | Medium | TTL + KB version invalidation |
| Memory pressure from cache | Medium | LRU eviction, size limits |
| Shorter context missing info | Medium | Monitor and adjust if needed |

---

## Phase Details

- [Phase 1: Config Tuning](./phase-01-config-tuning.md)
- [Phase 2: Model Optimization](./phase-02-model-optimization.md)
- [Phase 3: Caching Layer](./phase-03-caching-layer.md)

---

## Research References

- [researcher-01-llm-cpu-optimization.md](./research/researcher-01-llm-cpu-optimization.md)
- [researcher-02-rag-caching.md](./research/researcher-02-rag-caching.md)
- `plans/reports/brainstorm-260111-2329-rag-performance-optimization.md` - Brainstorm report

---

## Unresolved Questions

1. **Memory budget for cache?** Need to check available RAM on production server
2. **Acceptable quality threshold?** Need user feedback on shorter answers
3. **Multi-user cache sharing?** Current design assumes single-user; may need Redis for multi-user
4. **GPU availability?** If GPU becomes available, priorities shift significantly
