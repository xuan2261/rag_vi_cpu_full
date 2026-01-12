# RAG Pipeline Optimization - Brainstorm Report

**Date:** 2026-01-12 07:31
**Session Analyzed:** debug_1768175589952
**Query:** "điều kiện giảng viên chính là gì"
**Total Duration:** 79.69s

---

## 1. Problem Statement

RAG pipeline có thời gian response quá chậm (~80s) cho một query đơn giản. Cần tối ưu toàn diện để đạt response time chấp nhận được (<10s cho GPU, <30s cho CPU).

### Current Performance Breakdown

| Step | Time | % Total | Status |
|------|------|---------|--------|
| Query preprocessing | 0.36s | 0.5% | ✅ OK |
| Embedding encode | 0.05s | 0.1% | ✅ OK |
| BM25 search | 0.004s | 0% | ✅ OK |
| Hybrid fusion | 0.03s | 0% | ✅ OK |
| Reranking | 3.89s | 4.9% | ⚠️ Could improve |
| LLM generation | 75.35s | 94.5% | 🔴 Critical |

---

## 2. Root Cause Analysis

### 2.1 LLM Generation Bottleneck (Critical)
- **Model:** Arcee-VyLinh.Q4_K_M.gguf
- **Speed:** 2.73 tokens/second (CPU-bound)
- **Context:** 12,447 tokens input
- **Output:** 205 tokens generated
- **Issue:** No GPU acceleration, large context size

### 2.2 Reranking Overhead
- 3.89s for 6 passages = ~650ms/passage
- FlagEmbedding/BGE reranker on CPU
- Could be parallelized or cached

### 2.3 Context Size
- 12,447 tokens is excessive for a simple query
- 5 passages with full article content
- No compression or summarization

### 2.4 Search Configuration
- Alpha=0.9 → too heavily weighted toward semantic
- BM25_boost=0.7 → could be higher for legal docs
- Pool size 60 → might be overkill

---

## 3. Evaluated Approaches

### Approach A: GPU-First Strategy
**Description:** Enable GPU acceleration for LLM and reranker

| Pros | Cons |
|------|------|
| 10-50x speed improvement | Requires GPU hardware |
| Minimal code changes | Higher power consumption |
| Best quality maintained | Memory constraints possible |

**Verdict:** Best if GPU available, otherwise skip to Approach B

### Approach B: Model Optimization Strategy
**Description:** Use smaller/faster models and quantization

| Pros | Cons |
|------|------|
| Works on existing CPU | Slight quality reduction |
| 2-5x faster | May need prompt tuning |
| No hardware changes | Still slower than GPU |

**Recommended models:**
- Qwen2.5-1.5B-Instruct-GGUF (fast, decent quality)
- Phi-3-mini-4k-instruct-gguf (very fast, good for simple queries)
- VietAI VinaLLaMA (if Vietnamese quality critical)

### Approach C: Pipeline Optimization Strategy
**Description:** Reduce context, add caching, tune parameters

| Pros | Cons |
|------|------|
| Improves all scenarios | More complex implementation |
| Reduces token costs | Needs testing/tuning |
| Cumulative benefits | Cache invalidation complexity |

---

## 4. Final Recommended Solution

### Multi-Phase Optimization Plan

#### Phase 1: Quick Wins (1-2 hours)
1. **Reduce top_k from 5 to 3** for final context
2. **Set max_context_tokens = 6144**
3. **Enable llama.cpp optimizations** (AVX2/AVX512)
4. **Tune hybrid search:** alpha=0.75, bm25_boost=1.0

**Expected improvement:** 20-30% faster

#### Phase 2: Caching Layer (4-6 hours)
1. **Embedding cache** - hash-based LRU cache
2. **Search result cache** - exact query match
3. **Rerank score cache** - query+doc pair
4. **Warm cache strategy** - preload common queries

**Expected improvement:** 50-80% faster for cached queries

#### Phase 3: Reranker Optimization (2-4 hours)
1. **Reduce candidates** from 6 to 4 before reranking
2. **Consider lighter model** (MiniLM-L6 vs L12)
3. **Batch processing** all passages at once
4. **GPU offload** if available

**Expected improvement:** 50-70% faster reranking

#### Phase 4: LLM Optimization (2-4 hours)
1. **GPU acceleration** via llama-cpp-python with CUDA
2. **Alternative:** Use smaller model for simple queries
3. **Speculative decoding** with draft model
4. **Context compression** - summarize long passages

**Expected improvement:** 5-50x faster depending on hardware

#### Phase 5: Architecture Improvements (4-8 hours)
1. **Async pipeline** - parallel embedding + BM25
2. **Early streaming** - first token ASAP
3. **Query classification** - route simple/complex differently
4. **Tiered response** - fast summary, then detailed

---

## 5. Implementation Considerations

### 5.1 Configuration Changes
```python
# config/rag_config.py

# Phase 1: Quick wins
SEARCH_CONFIG = {
    "top_k": 3,  # Reduced from 5
    "pool_size": 40,  # Reduced from 60
    "hybrid_alpha": 0.75,  # Reduced from 0.9
    "bm25_boost": 1.0,  # Increased from 0.7
    "max_context_tokens": 6144,  # New limit
}

# Phase 2: Caching
CACHE_CONFIG = {
    "embedding_cache_size": 10000,
    "embedding_cache_ttl": 3600,
    "search_cache_size": 5000,
    "search_cache_ttl": 1800,
    "enable_semantic_cache": True,
}

# Phase 3: Reranking
RERANK_CONFIG = {
    "max_candidates": 4,  # Reduced from 6
    "batch_size": 4,
    "model": "BAAI/bge-reranker-base",  # or lighter
    "use_gpu": True,  # If available
}

# Phase 4: LLM
LLM_CONFIG = {
    "n_gpu_layers": -1,  # All layers on GPU
    "n_ctx": 8192,  # Reduced context window
    "n_batch": 512,
    "use_mmap": True,
    "use_mlock": False,
}
```

### 5.2 Code Changes Required

| File | Changes |
|------|---------|
| `index_and_run.py` | Add caching layer, update configs |
| `core/config_values.py` | New configuration options |
| `routes/ask.py` | Cache integration, early streaming |
| `core/cache.py` | New cache module (create) |
| `core/context_optimizer.py` | Context compression (create) |

### 5.3 Risks

| Risk | Mitigation |
|------|------------|
| Cache invalidation | TTL-based + manual invalidate API |
| Quality degradation with smaller context | A/B test, monitoring |
| Model compatibility | Test before deploy |
| Memory usage | Monitor, set limits |

---

## 6. Success Metrics

| Metric | Current | Target (CPU) | Target (GPU) |
|--------|---------|--------------|--------------|
| Total response time | 79.69s | <30s | <5s |
| LLM tokens/sec | 2.73 | 8-10 | 30-50 |
| Reranking time | 3.89s | <2s | <0.5s |
| Cache hit rate | 0% | >40% | >40% |
| Answer quality | Baseline | Same | Same |

### Validation Criteria
1. Response time meets targets
2. Answer quality maintained (manual review 50 queries)
3. No increase in error rate
4. Memory usage within limits

---

## 7. Next Steps

1. **Create detailed implementation plan** with file-by-file changes
2. **Set up benchmarking** - capture baseline metrics
3. **Implement Phase 1** (quick wins) first
4. **Test and measure** before each phase
5. **Iterate** based on results

---

## 8. Unresolved Questions

1. **GPU availability?** - Determines Phase 4 approach
2. **Acceptable quality tradeoff?** - For smaller models
3. **Cache storage backend?** - Redis vs in-memory
4. **Monitoring infrastructure?** - For metrics collection
5. **Rollback strategy?** - Feature flags needed?

---

**Report Generated:** 2026-01-12 07:31
**Analysis Duration:** ~15 minutes
**Confidence Level:** High (based on actual debug session data)
