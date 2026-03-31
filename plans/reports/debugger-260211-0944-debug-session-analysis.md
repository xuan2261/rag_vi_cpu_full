# Debug Session Analysis: debug_1770777462535

**Date:** 2026-02-11 | **Debugger:** ae086d3

---

## 1. Session Overview

| Field | Value |
|---|---|
| **Session ID** | `debug_1770777462535` |
| **Question** | "giang vien chinh can nhung dieu kien gi?" |
| **Knowledge Base** | `chucdanh` (100 chunks) |
| **Start** | 09:37:42.535 |
| **End** | 09:39:44.074 |
| **Total Duration** | **121.54s (~2 min)** |
| **Response Mode** | `rag_streaming` |
| **Errors** | 0 |

### Models Used
- **LLM:** `Arcee-VyLinh.Q4_K_M.gguf` (local GGUF, Q4_K_M quantization)
- **Embedding:** `vietnamese-bi-encoder`
- **Reranker:** enabled (BGE cross-encoder)

### Pipeline Config
- `use_hybrid`: true | `use_reranker`: true | `multi_hop`: false
- `top_k`: 5 | `force_vietnamese`: true | `streaming`: true
- `temperature`: 0.1 | `max_tokens`: 1500

---

## 2. Trace Steps (chronological)

### Step 1: `request_start` -- 0.0006s
- Function: `api_ask_stream` (line 466)
- Initializes request params, no computation

### Step 2: `query_preprocessing` -- 0.414s
- Function: `hybrid_search` (line 824)
- Query normalized (unchanged): "giang vien chinh can nhung dieu kien gi?"
- **Augmented query** (synonym expansion): adds "dieu kien yeu cau toi thieu tieu chuan can co ... giang vien giao vien nha giao giang day dung lop giang vien chinh"
- Effective pool: **80/100 chunks** (20% filtered out)
- Parallel search enabled

### Step 3: `hybrid_fusion` -- 0.055s
- Function: `hybrid_search` (line 1048)
- `fusion_alpha`: 0.85 (heavily favors semantic) | `bm25_boost`: 0.5
- Total candidates: **90**

**FAISS (semantic) top-5 scores:**

| Chunk ID | Score |
|---|---|
| 30 | 0.5807 |
| 24 | 0.5799 |
| 19 | 0.5787 |
| 23 | 0.5157 |
| 21 | 0.5085 |

**BM25 (keyword) top-5 scores:**

| Chunk ID | Score |
|---|---|
| 50 | 19.847 |
| 41 | 19.761 |
| 37 | 19.596 |
| 95 | 19.318 |
| 13 | 19.282 |

**Final fused scores (top-10):**

| Chunk ID | Fused Score | Note |
|---|---|---|
| 30 | 2.758 | FAISS winner |
| 24 | 2.742 | FAISS #2 |
| 23 | 2.207 | |
| 21 | 2.150 | |
| 27 | 2.037 | |
| 29 | 1.886 | |
| 26 | 1.572 | |
| 16 | 1.476 | |
| 20 | 1.404 | |
| 18 | 1.391 | |

**Observation:** BM25 top chunks (13, 95, 37, 41, 50) did NOT make it into final top-10. The high `fusion_alpha=0.85` means FAISS dominates final ranking. BM25's contribution is marginal.

### Step 4: `function_hybrid_search` (wrapper) -- logged at 09:37:43.005
- Wrapper timing for the full `hybrid_search` function call
- Contains the full chunks corpus (100 chunks from `TieuChuanChucDanhSQKT_X.pdf`)

### Step 5: `reranking` -- **4.844s**
- Function: `rerank_passages` (line 1073)
- Input: top candidates from hybrid search
- **Reranker scores (final 5 passages sent to LLM):**

| Rank | Article | Rerank Score | Content Summary |
|---|---|---|---|
| 1 | Dieu 23 - Giang vien chinh truong si quan, truong dai hoc | **0.9910** | Exact match - full conditions for "Giang vien chinh" |
| 2 | Dieu 17 - Giang vien chinh Hoc vien Quoc phong | **0.9868** | Same role, different institution |
| 3 | Dieu 22 - Giang vien truong si quan, truong dai hoc | **0.8906** | Base "Giang vien" (not "chinh") |
| 4 | Dieu 19 - Giang vien hoc vien chuyen nganh | **0.8550** | Base "Giang vien" for academies |
| 5 | Dieu 29 - Giao vien chinh truong quan su | **0.9683** | "Giao vien chinh" (teacher, not lecturer) |

**Observation:** Reranker correctly identifies Dieu 23 as most relevant (0.991). Good precision. But Dieu 31 (Giao vien truong trung cap, score 0.616) and Dieu 28 (Giao vien truong quan su, score 0.623) also passed -- lower relevance but still in top results.

### Step 6: `llm_generation` -- **116.225s** (BOTTLENECK)
- Function: `create_streaming_response_generator` (line 337)

| Metric | Value |
|---|---|
| Prompt length | 15,343 chars |
| Context length | 15,046 chars |
| Generation time | **115.73s** |
| Tokens generated | **634 tokens** |
| Tokens/second | **5.48 tps** |
| Answer length | 2,324 chars |
| Temperature | 0.1 |
| Max tokens | 1,500 |

### Step 7: `response_complete` -- 0.00005s (metadata only)

**Final summary metrics:**

| Metric | Value |
|---|---|
| Total time | **121.10s** |
| Retrieval time | **4.90s** (4.0%) |
| Generation time | **115.73s** (95.6%) |
| Citations | 5 |
| Context passages | 5 |

---

## 3. Final Answer Quality

The LLM produced a structured, accurate answer covering 5 categories:
1. **Bang cap** - Thac si / Chuyen khoa cap I tro len
2. **Thoi gian giu ngach** - Toi thieu 06 nam
3. **Chung chi** - Boi duong nghiep vu su pham
4. **Ngoai ngu** - Bac 3 tro len
5. **Thanh tich hoat dong chuyen mon** - De tai, giao trinh, bai bao, huong dan hoc vien

**Assessment:** Answer is correct, well-structured, draws primarily from Dieu 23 (Giang vien chinh truong si quan, truong dai hoc). Answer is comprehensive and cites specific conditions.

---

## 4. Performance Bottleneck Analysis

```
[request_start]  0.001s  |
[preprocessing]  0.414s  ||
[hybrid_fusion]  0.055s  |
[reranking]      4.844s  |||||||
[llm_generation] 116.2s  ||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||
[response_done]  0.000s  |
                 ------
Total:           121.5s
```

### Primary Bottleneck: LLM Generation (95.6% of total time)
- **5.48 tps** is very slow -- typical for CPU-only inference with a GGUF model
- 634 tokens at 5.48 tps = ~116s is mathematically consistent
- Q4_K_M quantization is memory-efficient but still CPU-bound
- Context of 15K chars (~4K tokens input) adds to computation

### Secondary: Reranking (4.0%)
- 4.84s for cross-encoder reranking on CPU is acceptable but not fast
- This is the BGE reranker processing ~10 candidate passages

### Negligible: Retrieval + Fusion (<0.5s)
- FAISS + BM25 search is fast and well-optimized

---

## 5. Recommendations

### Performance
1. **GPU inference** would bring LLM generation from ~116s to ~5-10s (10-20x speedup)
2. **Reduce max_tokens** from 1500 to 800-1000 if shorter answers acceptable
3. **Reduce context passages** from 5 to 3 -- passages #3-#5 (Dieu 22, 19, 29) add marginal value for this query
4. **Consider smaller model** or higher quantization (Q5/Q6) for speed-quality tradeoff

### Retrieval Quality
5. **BM25 contribution is minimal** with `fusion_alpha=0.85`. Consider lowering to 0.7 to give keyword matching more weight
6. **Time to first token** metric is missing -- would be useful for streaming UX analysis

### No Errors
- Zero errors across all 7 trace steps
- Pipeline executed cleanly end-to-end

---

## 6. Unresolved Questions

- Time-to-first-token (TTFT) not captured in traces -- important for streaming UX
- Memory usage shows 0.0 for all steps -- instrumentation may not be capturing this correctly
- No info on whether `n_threads` or `n_gpu_layers` params were set for llama.cpp backend
- BM25 top chunks (IDs 13, 50, 41, 37, 95) never appeared in final results -- unclear if they contained relevant content that was lost due to high fusion_alpha
