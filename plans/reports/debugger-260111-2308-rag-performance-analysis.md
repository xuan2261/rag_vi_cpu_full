# RAG Performance Analysis - Slow Response Time

**Date:** 2026-01-11 23:08
**Debugger ID:** af6bade
**Status:** COMPLETED

---

## Executive Summary

Analyzed RAG system log showing **133 second total response time**. Primary bottleneck identified:

| Component | Time | % of Total | Severity |
|-----------|------|------------|----------|
| LLM Generation | 126.6s | **95.2%** | CRITICAL |
| Reranking | 6.0s | 4.5% | Medium |
| Retrieval | 0.07s | 0.05% | OK |
| Other | 0.3s | 0.25% | OK |

**Root Cause:** CPU-only LLM inference at 4.7 TPS is expected behavior for current configuration.

---

## Timing Breakdown

### Full Pipeline Timeline

```
23:00:36.766  Request received
23:00:36.928  Index loading started
23:00:36.937  Index loaded (cached)              [  9ms]
23:00:37.094  Retrieval started
23:00:37.169  Retrieval completed                [ 75ms]
              - Embedding: 46ms
              - BM25: 3ms
              - Hybrid fusion: 26ms
23:00:38.315  Reranker loaded                    [1.1s - lazy load]
23:00:43.170  Reranking completed                [5.99s]
23:00:43.186  Context formatted                  [ 16ms]
23:00:43.188  LLM streaming started
23:02:50.156  LLM generation completed           [126.6s]

TOTAL: ~133 seconds
```

### Component Analysis

| Stage | Duration | Notes |
|-------|----------|-------|
| Request parsing | <1ms | OK |
| Index load | 9ms | Cached, OK |
| Embedding query | 46ms | OK |
| BM25 scoring | 3ms | OK |
| Hybrid fusion + filtering | 26ms | OK |
| **Reranker load** | **1.1s** | Lazy-loaded each request |
| **Reranking inference** | **5.99s** | 10 pairs, CPU-only |
| Context formatting | 16ms | OK |
| **LLM generation** | **126.6s** | 595 tokens @ 4.7 TPS |

---

## Bottleneck #1: LLM Generation (CRITICAL)

### Metrics
- **Generation time:** 126.641s
- **Total time:** 133.066s
- **Tokens generated:** 595
- **Speed:** 4.7 tokens/second

### Root Cause
CPU-only inference with large model:
- Model: `Arcee-VyLinh.Q4_K_M.gguf` (quantized Vietnamese LLM)
- Config: `gpu_layers: 0` (full CPU)
- Context: 8192 tokens
- Threads: 8

### Why 4.7 TPS is Expected
- Q4_K_M quantization on CPU typically achieves 3-8 TPS
- 4.7 TPS is within normal range for this configuration
- Not a bug - this is hardware limitation

### Recommendations

| Priority | Action | Expected Improvement |
|----------|--------|---------------------|
| HIGH | Enable GPU layers if available | 10-50x faster |
| MEDIUM | Reduce `max_tokens` response limit | Proportional reduction |
| MEDIUM | Use smaller model (1.5B-3B params) | 2-3x faster |
| LOW | Optimize `n_threads` (test 4,6,8) | 10-30% possible |

**GPU Configuration (if available):**
```json
{
  "model_settings": {
    "gpu_layers": 35,  // or -1 for all layers
    "threads": 4       // reduce when using GPU
  }
}
```

---

## Bottleneck #2: Reranking (Medium)

### Metrics
- **Reranker load:** 1.1s (lazy-loaded)
- **Reranking inference:** 5.99s
- **Pairs processed:** 10
- **Rate:** ~0.6s per pair

### Root Cause
1. **Lazy loading:** Reranker loaded on first request, not preloaded
2. **CPU-only:** `bge-reranker-v2-m3` running on CPU
3. **Cross-encoder architecture:** Must process each query-passage pair

### Evidence from Config
```json
"reranker_model_path": "d:\\NCKH_2025\\rag_vi_cpu_full\\models\\bge-reranker-v2-m3"
```
- Model size: ~560MB
- No GPU acceleration configured

### Recommendations

| Priority | Action | Expected Improvement |
|----------|--------|---------------------|
| HIGH | Preload reranker at startup | Eliminate 1.1s cold start |
| MEDIUM | Reduce candidates from 10 to 5-6 | 40-50% faster |
| MEDIUM | Pre-filter low-score passages | Fewer pairs to rerank |
| LOW | Enable fp16 if CPU supports | 10-20% possible |

---

## Bottleneck #3: Reranker Lazy Loading

### Symptom
```
23:00:37.169  Retrieval completed
23:00:38.315  Reranker loaded     ← 1.1s delay!
```

### Root Cause
Reranker not preloaded at startup - only embedding and LLM are preloaded:
```
[PRELOAD] Pre-loading embedding model...
[PRELOAD] Pre-loading LLM model...
# Reranker NOT preloaded!
```

### Fix
Add reranker to preload sequence in `index_and_run.py`:
```python
# After LLM preload
rag_logger.info("PRELOAD", "Pre-loading reranker model...")
load_reranker()  # Add this call
rag_logger.info("PRELOAD", "Reranker pre-loaded successfully")
```

---

## Performance Summary

### Current State (CPU-only)
```
Total Response Time: ~133s
├── Retrieval:    0.08s (0.06%)
├── Reranking:    7.1s  (5.3%)  [includes 1.1s load]
├── LLM Gen:    126.6s (95.2%)
└── Overhead:     0.3s  (0.2%)
```

### Expected After Quick Fixes
```
After preloading reranker:    ~132s (-1s)
After reducing candidates:    ~129s (-3s)
```

### Expected With GPU (if available)
```
With GPU offload (35 layers): ~10-15s total
├── Retrieval:    0.08s
├── Reranking:    2-3s
├── LLM Gen:      8-12s (50+ TPS)
└── Overhead:     0.3s
```

---

## Quick Wins Checklist

- [ ] **Preload reranker at startup** - Saves 1.1s per first request
- [ ] **Reduce rerank candidates** - Change `fetch_top_k` from 10 to 5-6
- [ ] **Check GPU availability** - Run `nvidia-smi` to check
- [ ] **If GPU available** - Set `gpu_layers: 35` or higher
- [ ] **Reduce max response tokens** - If responses can be shorter

---

## Comparison with Previous Report

Previous analysis (debugger-260111-2125):
- LLM: 181 tokens in 36.7s = 4.9 TPS
- Reranking: 4.7s

Current analysis:
- LLM: 595 tokens in 126.6s = 4.7 TPS
- Reranking: 6.0s

**Conclusion:** Performance is consistent. Longer response (595 vs 181 tokens) explains longer generation time. TPS is stable at ~4.7-4.9.

---

## Unresolved Questions

1. **GPU availability?** Need `nvidia-smi` check to confirm if GPU acceleration possible
2. **Reranker preload?** Why wasn't reranker added to startup preload?
3. **Response length control?** Is 595 tokens typical or can it be reduced?
4. **Model choice?** Is Arcee-VyLinh the optimal model for CPU inference?

---

## Appendix: Key Log Excerpts

**Retrieval Performance (OK):**
```
[TIMING] Retrieval timing - embed=0.046s bm25=0.003s total=0.074s
```

**Reranking (Slow but expected):**
```
[TIMING] Reranking time: 5.999s
[RETRIEVE] Rerank preview: [('Tieuchuanchucdanhsqkt X', 0.981), ...]
```

**LLM Generation (Primary bottleneck):**
```
[LLM] Streaming generation completed - tokens=595, gen_time=126.641s, total_time=133.066s, tps=4.7
```
