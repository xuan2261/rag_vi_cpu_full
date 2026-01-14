# Scout Report: RAG Pipeline Optimization

**Date:** 2026-01-12
**Scope:** RAG pipeline files for optimization analysis
**Status:** Complete

---

## 1. LLM Loading and Configuration

### Core Files

| File | Purpose | Key Functions |
|------|---------|---------------|
| `index_and_run.py` | Main entry, LLM loading | `load_llm()`, `load_emb()`, `load_reranker()` |
| `core/model_loader.py` | Model utilities | `ModelCache`, `normalize_embedding_model_path()` |
| `core/config_values.py` | RAGConfig singleton | `RAGConfig`, `get_config()` |

### LLM Config Parameters
- CTX_LEN: 16384
- N_GPU_LAYERS: 0 (CPU-only)
- N_THREADS: os.cpu_count()
- MAX_TOKENS: 600

### Optimization Opportunities
- Model warmup on startup
- Lazy loading optimization
- Memory mapping already enabled

---

## 2. Hybrid Search Implementation

### Core Files

| File | Purpose | Key Functions |
|------|---------|---------------|
| `index_and_run.py` (L759-992) | Hybrid search | `hybrid_search()` |
| `core/search.py` | Search utilities | `calculate_hybrid_score()`, `multi_hop_context()` |
| `core/rrf_fusion.py` | RAG Fusion | `rag_fusion_search()`, `fuse_with_rrf()` |

### Config
- HYBRID_ALPHA: 0.9 (FAISS weight)
- BM25_BOOST: 0.7
- HYBRID_POOL: 60
- RRF_K: 60

### Optimization Opportunities
- Parallel FAISS + BM25 execution
- Pool size tuning
- Enable RAG Fusion (disabled by default)

---

## 3. Reranking Implementation

### Core Files

| File | Purpose | Key Functions |
|------|---------|---------------|
| `index_and_run.py` (L1070+) | Reranker | `load_reranker()`, `rerank_passages()` |
| `core/crag_evaluation.py` | CRAG-lite | `crag_lite_pipeline()`, `grade_relevance_batch()` |

### Config
- Reranker: bge-reranker-v2-m3
- Min score threshold: 0.15
- CRAG_THRESHOLD: 0.5 (disabled by default)

### Optimization Opportunities
- Batch size tuning
- Enable CRAG-lite for precision
- Threshold optimization

---

## 4. Context Building and Token Management

### Core Files

| File | Purpose | Key Functions |
|------|---------|---------------|
| `core/search.py` | Context formatting | `format_context_with_token_limit()`, `reorder_context()` |
| `core/context.py` | Context filtering | `filter_context_by_query_intent()` |
| `core/text_processing.py` | Text utilities | `estimate_tokens()`, `clean_response_text()` |

### Token Limits
- Max context: 12000 tokens
- Max passage: 1500 chars
- Estimation: len(text) // 4

### Optimization Opportunities
- Better token estimation for Vietnamese
- Lost-in-Middle reordering (implemented)

---

## 5. Caching Layer

### Core Files

| File | Purpose | Key Functions |
|------|---------|---------------|
| `core/cache.py` | Two-tier cache | `RAGCache`, `get_cache()` |

### Config
- CACHE_ENABLED: True
- CACHE_MAX_ENTRIES: 1000
- CACHE_TTL_SECONDS: 86400
- CACHE_SEMANTIC_THRESHOLD: 0.92

### Cache Tiers
1. Tier 1 (Exact): SHA256 hash
2. Tier 2 (Semantic): Embedding similarity

### Optimization Opportunities
- Lower semantic threshold for more hits
- Eviction policy tuning

---

## 6. API Routes

### Core Files

| File | Purpose | Key Functions |
|------|---------|---------------|
| `routes/ask.py` | Q&A endpoints | `api_ask()`, `api_ask_stream()` |
| `routes/state.py` | App state | `AppState`, `get_app_state()` |

### Request Parameters
- question: 1-10000 chars
- top_k: 1-50 (default 5)
- use_hybrid: True
- use_reranker: True

---

## 7. State Management

### Core Files

| File | Purpose |
|------|---------|
| `routes/state.py` | FastAPI state singleton |
| `core/rag_context.py` | DI container |

---

## 8. Key Optimization Summary

### High Impact
1. Parallel FAISS + BM25 search
2. Cache semantic threshold tuning
3. Batch reranking optimization

### Medium Impact
1. Enable RAG Fusion
2. Enable CRAG-lite
3. Model warmup

### Already Optimized
1. Model caching (singleton)
2. Index caching (per-KB)
3. Thread-safe operations

---

## 9. File List

### Core Pipeline
- `d:/NCKH_2025/rag_vi_cpu_full/index_and_run.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/search.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/config_values.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/model_loader.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/context.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/text_processing.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/cache.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/rrf_fusion.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/crag_evaluation.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/rag_context.py`

### API Routes
- `d:/NCKH_2025/rag_vi_cpu_full/routes/ask.py`
- `d:/NCKH_2025/rag_vi_cpu_full/routes/state.py`

### Supporting
- `d:/NCKH_2025/rag_vi_cpu_full/core/query.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/chunking.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/constants.py`
- `d:/NCKH_2025/rag_vi_cpu_full/core/kb_utils.py`
- `d:/NCKH_2025/rag_vi_cpu_full/rag_logger.py`
- `d:/NCKH_2025/rag_vi_cpu_full/rag_debugger.py`

---

## Unresolved Questions

1. RAG Fusion performance impact - needs benchmarking
2. CRAG-lite latency overhead - LLM grading adds 100-200ms per batch
3. Optimal HYBRID_ALPHA for Vietnamese legal docs
4. Semantic cache threshold 0.92 may be too conservative
