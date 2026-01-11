# RAG Performance Optimization - Brainstorm Report

**Date:** 2026-01-11 23:29
**Session:** debug_1768147236766
**Target:** < 15 seconds response time (CPU-only)

---

## 1. Problem Statement

### Current Performance (Baseline)
| Metric | Value | Status |
|--------|-------|--------|
| Total Response Time | 133.39s | ❌ Unacceptable |
| LLM Generation | 126.98s (95%) | ❌ Critical bottleneck |
| Reranking | 6.00s (4.5%) | ⚠️ Secondary bottleneck |
| Retrieval | 0.40s (0.3%) | ✅ Acceptable |
| Tokens/Second | 4.7 tok/s | ❌ Very slow |

### Root Causes
1. **7B model on CPU** - Too large for fast inference
2. **Long context** - 14,430 chars input
3. **Too many passages** - 10 reranked, 5 in context
4. **No caching** - Every query processes fully

---

## 2. Constraints & Requirements

- **Hardware:** CPU-only (no GPU)
- **Target:** < 15 seconds response time
- **Language:** Vietnamese legal documents
- **Quality:** Shorter answers acceptable
- **Scope:** Full optimization (config + model + architecture)

---

## 3. Proposed Solutions

### 3.1 Configuration Tuning (Phase 1)

```yaml
# Before
top_k: 5
pool_size: 60
max_passage_chars: ~2800
rerank_top_n: 10
fusion_alpha: 0.9
bm25_boost: 0.7
max_tokens: 1200

# After
top_k: 3
pool_size: 30
max_passage_chars: 1500
rerank_top_n: 5
fusion_alpha: 0.7
bm25_boost: 1.0
max_tokens: 600
```

**Expected Impact:** 133s → 65-70s (50% reduction)

### 3.2 Model Optimization (Phase 2)

#### Models to Benchmark

| Model | Size | Est. Speed | Vietnamese | Priority |
|-------|------|------------|------------|----------|
| Qwen2.5-3B-Instruct.Q4_K_M | 3B | 12-15 tok/s | Good | ⭐⭐⭐ |
| Vistral-7B-Chat.Q4_K_M | 7B | 5-7 tok/s | Excellent | ⭐⭐⭐ |
| SeaLLMs-v3-7B.Q3_K_M | 7B | 6-8 tok/s | Excellent | ⭐⭐ |
| Phi-3-mini-4k.Q5_K_M | 3.8B | 10-12 tok/s | Moderate | ⭐⭐ |
| Gemma-2-2B-IT.Q5_K_M | 2B | 18-22 tok/s | Basic | ⭐ |

#### llama.cpp Tuning
```python
n_ctx=4096          # Reduce from 8192
n_batch=512         # Increase batch size
n_threads=8         # Match CPU cores
flash_attn=True     # If supported
```

**Expected Impact:** 65s → 20-25s (70% reduction)

### 3.3 Caching Architecture (Phase 3)

```
Query Flow:
┌─────────┐     ┌──────────────┐     ┌────────────────┐
│  Query  │ ──→ │ Query Cache  │ ──→ │ Semantic Cache │
└─────────┘     │ (exact hash) │     │ (cosine >0.95) │
                └──────────────┘     └────────────────┘
                      │ hit              │ hit
                      ↓                  ↓
                 Return (<1s)       Return (~2s)

                      │ miss             │ miss
                      ↓                  ↓
              ┌───────────────────────────────┐
              │      Full RAG Pipeline        │
              │   (Optimized: ~12-15s)        │
              └───────────────────────────────┘
                            │
                            ↓
              ┌───────────────────────────────┐
              │    Cache Response + Return    │
              └───────────────────────────────┘
```

**Cache Configuration:**
- Query cache TTL: 24 hours
- Semantic similarity threshold: 0.95
- Max entries: 1000 (LRU eviction)
- Invalidation: On KB rebuild

**Expected Impact:** Average 12-15s (90%+ cached < 2s)

---

## 4. Implementation Roadmap

### Phase 1: Config Tuning (1-2 hours)
- [ ] Update `app_config.json` with new parameters
- [ ] Modify `hybrid_search()` pool size
- [ ] Add passage truncation logic
- [ ] Reduce rerank candidates
- [ ] Test and validate retrieval quality

### Phase 2: Model Switch (2-4 hours)
- [ ] Download candidate models
- [ ] Create benchmark script
- [ ] Run benchmarks with sample queries
- [ ] Compare quality vs speed tradeoffs
- [ ] Select best model for production
- [ ] Update llama.cpp parameters

### Phase 3: Caching Layer (4-6 hours)
- [ ] Implement `QueryCache` class (exact match)
- [ ] Implement `SemanticCache` class (embedding similarity)
- [ ] Add cache middleware to `/ask` endpoint
- [ ] Add cache invalidation on KB rebuild
- [ ] Add cache metrics to analytics

### Phase 4: Testing & Validation
- [ ] Run full test suite
- [ ] Performance benchmarks (10 queries)
- [ ] Quality evaluation (human review)
- [ ] Monitor production metrics

---

## 5. Success Metrics

| Metric | Current | Target | Stretch |
|--------|---------|--------|---------|
| P50 Response Time | 133s | < 15s | < 10s |
| P95 Response Time | - | < 20s | < 15s |
| Cached Response | N/A | < 2s | < 1s |
| Tokens/Second | 4.7 | > 10 | > 15 |
| Answer Quality | Baseline | ≥ 90% | 100% |

---

## 6. Trade-offs & Risks

| Decision | Trade-off | Mitigation |
|----------|-----------|------------|
| Smaller model (3B) | Possible quality drop | A/B testing, fallback to 7B |
| Shorter context | May miss info | Increase if answer incomplete |
| Aggressive caching | Stale responses | TTL + manual invalidation |
| Less reranking | Lower precision | Monitor retrieval accuracy |

---

## 7. Files to Modify

```
index_and_run.py          # Main pipeline, add caching
app_config.json           # Config parameters
routes/ask.py             # Cache middleware
core/cache.py             # NEW: Cache implementation
core/config_values.py     # Config schema updates
scripts/benchmark_models.py  # NEW: Model benchmark
tests/test_cache.py       # NEW: Cache tests
```

---

## 8. Next Steps

1. **Immediate:** Create detailed implementation plan
2. **Phase 1:** Config tuning (quick wins)
3. **Phase 2:** Model benchmarking
4. **Phase 3:** Caching implementation
5. **Ongoing:** Monitor and iterate

---

## 9. Unresolved Questions

1. Memory constraints for caching? Need to check available RAM
2. Acceptable quality threshold for smaller models?
3. Cache invalidation strategy when source docs update?
4. Need to support multi-user concurrent cache access?

---

**Report Generated:** 2026-01-11 23:35
**Analyst:** Brainstormer Agent
