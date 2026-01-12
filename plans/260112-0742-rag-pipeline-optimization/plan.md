---
title: "RAG Pipeline Full Optimization"
description: "Optimize RAG pipeline from 80s to <30s (CPU) / <5s (GPU)"
status: completed
priority: P1
effort: 16h
branch: master
tags: [performance, rag, optimization, caching, llm]
created: 2026-01-12
completed: 2026-01-12
---

# RAG Pipeline Full Optimization Plan

## Problem Statement
- **Current**: 79.69s total response time
- **Bottleneck**: LLM generation 75.35s (94.5%), 2.73 tok/s
- **Target**: <30s CPU, <5s GPU

## Phase Overview

| Phase | Focus | Effort | Expected Gain |
|-------|-------|--------|---------------|
| [Phase 1](phase-01-quick-wins.md) | Config tuning | 2h | 20-30% | **COMPLETED** 2026-01-12 |
| [Phase 2](phase-02-caching-enhancement.md) | Cache layer | 4h | 50-80% (cached) | **COMPLETED** 2026-01-12 |
| [Phase 3](phase-03-reranker-optimization.md) | Reranker | 3h | 50-70% rerank | **COMPLETED** 2026-01-12 |
| [Phase 4](phase-04-llm-optimization.md) | LLM/GPU | 4h | 5-50x | **COMPLETED** 2026-01-12 |
| [Phase 5](phase-05-architecture-improvements.md) | Async/streaming | 3h | 30-40% | **COMPLETED** 2026-01-12 |

## Key Files

| File | Changes |
|------|---------|
| `core/config_values.py` | New config params |
| `core/cache.py` | Embedding/rerank cache |
| `index_and_run.py` | Pipeline changes |
| `routes/ask.py` | Cache integration |
| `core/search.py` | Context limit |

## Success Criteria

| Metric | Current | Target CPU | Target GPU |
|--------|---------|------------|------------|
| Total time | 79.69s | <30s | <5s |
| Token/sec | 2.73 | 8-10 | 30-50 |
| Rerank time | 3.89s | <2s | <0.5s |
| Cache hit | 0% | >40% | >40% |

## Implementation Order
1. Phase 1 first (low risk, immediate gains)
2. Phase 4 if GPU available (biggest impact)
3. Phase 2 for repeated queries
4. Phase 3 + 5 for polish

## Dependencies
- Phase 2 depends on Phase 1 config
- Phase 4 GPU optional (fallback to CPU)
- Phase 5 can run parallel with Phase 3

## Risk Assessment
- **Low**: Phase 1, 2 (config/cache only)
- **Medium**: Phase 3, 5 (behavior changes)
- **High**: Phase 4 GPU (hardware dependent)

## Rollback Strategy
- Feature flags for each optimization
- A/B test before full deploy
- Keep original config as fallback

---

## Validation Summary

**Validated:** 2026-01-12
**Questions asked:** 7

### Confirmed Decisions

| Decision | User Choice | Impact |
|----------|-------------|--------|
| TOP_K passages | **Keep TOP_K=5** | More context for multi-hop |
| Semantic cache threshold | **0.88** | More cache hits |
| GPU behavior | **Auto-detect** | Use GPU if available |
| Fast model routing | **No** | Single model only |
| Context compression | **Yes** | Compress long passages |
| Async search | **Yes** | Parallel FAISS + BM25 |
| Rollback strategy | **Feature flags** | Env var toggles |

### Action Items
- [x] Phase 1: Keep TOP_K=5 (not reduce to 3)
- [x] Phase 4: Remove fast model routing
- [x] Phase 4: Add GPU auto-detection
- [x] All: Add feature flag env vars
