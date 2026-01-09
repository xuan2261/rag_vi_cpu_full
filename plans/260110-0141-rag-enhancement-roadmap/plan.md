---
title: "RAG Enhancement Roadmap"
description: "Implement RAG Fusion, CRAG-lite, and Graph RAG for HVHQ system"
status: pending
priority: P1
effort: 3-4 weeks equivalent
branch: master
tags: [rag, enhancement, fusion, crag, graph]
created: 2026-01-10
---

# RAG Enhancement Roadmap

## Overview

Nang cap he thong HVHQ RAG voi 3 giai doan: RAG Fusion (RRF), CRAG-lite evaluation, va Legal Document Graph RAG. Muc tieu: tang retrieval precision tu 70% len 85%, giam hallucination rate xuong <5%.

## Architecture Context

- Entry point: `index_and_run.py` (hybrid_search:720, rerank_passages:955)
- Core modules: `core/query.py`, `core/search.py`, `core/constants.py`
- Singletons: `RAGConfig`, `AppState`, `RAGContext`
- Latency budget: <8 seconds/query

## Phases

| Phase | Name | Status | Effort | LoC | Link |
|-------|------|--------|--------|-----|------|
| 1 | RAG Fusion + RRF | **completed** | 1 week | ~200 | [phase-01](./phase-01-rag-fusion-rrf.md) |
| 2 | CRAG-lite Evaluation | **completed** | 1-2 weeks | ~150 | [phase-02](./phase-02-crag-lite-evaluation.md) |
| 3 | Legal Graph RAG | **completed** | 2-3 weeks | ~500 | [phase-03](./phase-03-legal-graph-rag.md) |

## Integration Points

```
Query -> expand_query() -> [RAG Fusion] -> hybrid_search() -> [RRF merge]
      -> rerank_passages() -> [CRAG-lite] -> format_context() -> LLM
                           -> [Graph RAG parallel retrieval]
```

## Success Metrics

| Metric | Current | Target |
|--------|---------|--------|
| Retrieval precision@5 | ~70% | 85%+ |
| Hallucination rate | ~15% | <5% |
| Average latency | ~2s | <8s |

## Feature Flags

```python
# core/config_values.py additions
USE_RAG_FUSION = False      # Phase 1
USE_CRAG_EVALUATION = False # Phase 2
USE_GRAPH_RAG = False       # Phase 3
RRF_K = 60                  # RRF smoothing constant
CRAG_THRESHOLD = 0.5        # Relevance threshold
```

## Dependencies

- Phase 2 depends on Phase 1 (query variants reused)
- Phase 3 independent, can run parallel

## Research References

- [researcher-01-rag-fusion-rrf.md](./research/researcher-01-rag-fusion-rrf.md)
- [researcher-02-crag-graph-rag.md](./research/researcher-02-crag-graph-rag.md)
- [scout-01-rag-pipeline.md](./scout/scout-01-rag-pipeline.md)

## Constraints

- CPU-only environment
- Backwards compatible
- Preserve 156 existing tests
- Follow singleton patterns

---

## Validation Summary

**Validated:** 2026-01-10
**Questions asked:** 6

### Confirmed Decisions

| Decision | User Choice |
|----------|-------------|
| Query variant generation | Configurable per-deployment (USE_LLM_QUERY_EXPANSION flag) |
| CRAG relevance threshold | 0.5 (default, tunable) |
| Graph RAG scope | Separate graph per KB |
| Implementation order | Sequential: Phase 1 → 2 → 3 |
| Testing strategy | Unit + Integration tests |
| Rollout strategy | Feature flags OFF by default |

### Action Items

- [x] Plan validated - ready for implementation
- [ ] Ensure USE_LLM_QUERY_EXPANSION config flag is added to Phase 1
- [ ] Start with Phase 1: RAG Fusion + RRF
