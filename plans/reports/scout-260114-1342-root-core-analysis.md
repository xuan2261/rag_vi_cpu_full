# Scout Report: Root & Core Directory Analysis

**Report ID:** scout-260114-1342-root-core-analysis
**Date:** 2026-01-14
**Scope:** Root `./*.py` files and `core/` directory

---

## Executive Summary

Hệ thống RAG tiếng Việt của Học viện Hải quân với tổng cộng **14,179 LOC** (7,633 root + 6,546 core). Kiến trúc modular với Dependency Injection pattern, hỗ trợ hybrid search (FAISS + BM25), multi-phase RAG enhancements.

---

## Root Directory Analysis (7,633 LOC)

### Main Entry Points

| File | LOC | Purpose |
|------|-----|---------|
| `index_and_run.py` | 1,691 | **Main FastAPI app** - Routes, RAG pipeline, LLM generation |
| `kb_manager.py` | 594 | Knowledge base CRUD operations |
| `rag_debugger.py` | 619 | Step-by-step debug tracing system |
| `enhanced_features.py` | 530 | Advanced RAG features integration |
| `conversation_memory.py` | 486 | Multi-turn chat (root-level, superseded by core) |
| `model_performance_tracker.py` | 472 | Model benchmarking & comparison |
| `analytics.py` | 463 | Usage analytics & metrics |
| `deduplication.py` | 414 | Document deduplication |
| `batch_processor.py` | 404 | Batch Q&A processing |
| `server_integration.py` | 407 | Server integration utilities |
| `app_config.py` | 357 | Application settings persistence |
| `metadata_enhancer.py` | 387 | Document metadata enrichment |
| `rag_logger.py` | 315 | Structured logging system |
| `streaming_handler.py` | 261 | SSE streaming response handler |
| `streaming_llama.py` | 233 | Llama.cpp streaming wrapper |

### Key Configurations
- **Default Port:** 8686
- **Models:** Qwen2.5-3B (Q4_K_M), Vietnamese Bi-Encoder, BGE Reranker v2-m3
- **Context:** 8192 tokens, max 6144 context tokens

---

## Core Module Analysis (6,546 LOC)

### Architecture Pattern: **Singleton + Dependency Injection**

| File | LOC | Main Classes/Functions | Purpose |
|------|-----|------------------------|---------|
| `cache.py` | 541 | `RAGCache`, `EmbeddingCache`, `RerankCache` | Two-tier caching (exact + semantic) |
| `legal_graph.py` | 473 | `LegalGraphRAG` | Graph RAG for Vietnamese legal docs |
| `rag_context.py` | 427 | `RAGContext`, `init_rag_context()` | DI container for all dependencies |
| `context.py` | 362 | `filter_context_by_query_intent()`, `compress_passage()` | Context filtering, compression |
| `conversation_memory.py` | 351 | `ConversationManager`, `ConversationSession` | Multi-turn chat with disk persistence |
| `health.py` | 328 | `HealthChecker`, `PrometheusMetrics` | Health monitoring, Prometheus metrics |
| `query.py` | 323 | `expand_query()`, `detect_role_from_query()` | Query expansion, role detection |
| `crag_evaluation.py` | 291 | `crag_lite_pipeline()` | CRAG-lite document relevance filtering |
| `intent_classifier.py` | 274 | `IntentClassifier` | Keyword-based intent classification |
| `search.py` | 267 | `format_context_with_token_limit()`, `multi_hop_context()` | Hybrid search, multi-hop reasoning |
| `chunking.py` | 265 | `legal_chunk_article_based()`, `section_aware_chunks()` | Article-based legal doc chunking |
| `semantic_router.py` | 239 | `SemanticRouter` | Intent-based query routing |
| `prompt_manager.py` | 238 | `PromptManager`, `PromptTemplate` | YAML prompt templates, hot-reload |
| `__init__.py` | 234 | Exports | Package exports |
| `responses.py` | 225 | `APIResponse`, `APIError`, `success_response()` | Standardized API responses |
| `rrf_fusion.py` | 221 | `rag_fusion_search()`, `fuse_with_rrf()` | RAG Fusion with RRF scoring |
| `text_processing.py` | 210 | `normalize_text()`, `clean_response_text()` | Text normalization, cleaning |
| `kb_utils.py` | 193 | `calculate_quality_metrics()` | KB quality metrics |
| `async_utils.py` | 190 | Async utilities | Async helper functions |
| `model_loader.py` | 183 | `ModelCache`, `normalize_embedding_model_path()` | Thread-safe model caching |
| `config_values.py` | 174 | `RAGConfig` (singleton) | Central config from env vars |
| `async_search.py` | 154 | `parallel_search_sync()` | Parallel FAISS+BM25 search |
| `constants.py` | 146 | `RE_ARTICLE`, `ROLE_KEYWORDS`, `INTENT_KWS` | Regex patterns, role mappings |
| `detection.py` | 137 | `detect_role_rank_from_chunk()` | Role/rank detection |
| `config.py` | 60 | `safe_int_from_env()`, `safe_float_from_env()` | Safe env var parsing |
| `qa.py` | 40 | `try_canonical_answer()` | Canonical Q&A matching |

---

## Key Findings

### 1. Architecture Patterns

**Singleton Pattern (Thread-Safe):**
- `RAGConfig` - Central configuration
- `RAGContext` - DI container
- `ConversationManager` - Session management
- `IntentClassifier` - Intent classification
- `SemanticRouter` - Query routing
- `PromptManager` - Prompt templates
- `RAGCache`, `EmbeddingCache`, `RerankCache` - Caching layers

**State Management:**
```python
# routes/state.py provides AppState singleton
from routes.state import get_app_state
state = get_app_state()
```

### 2. RAG Pipeline Flow

```
Query → Intent Classification → Semantic Router
      ↓
Hybrid Search (FAISS + BM25) [parallel_search_sync]
      ↓
Optional: RAG Fusion (RRF) | CRAG-lite | Graph RAG
      ↓
Reranking (BGE Cross-Encoder)
      ↓
Context Filtering + Compression
      ↓
Prompt Template Rendering
      ↓
LLM Generation (Streaming/Sync)
```

### 3. Multi-Phase RAG Enhancements

| Phase | Feature | Module |
|-------|---------|--------|
| 1 | Prompt Templates | `prompt_manager.py` |
| 2 | Conversation Memory | `conversation_memory.py` |
| 3 | RAG Fusion (RRF) | `rrf_fusion.py` |
| 4 | CRAG-lite Evaluation | `crag_evaluation.py` |
| 5 | Semantic Router | `semantic_router.py`, `intent_classifier.py` |
| - | Graph RAG | `legal_graph.py` |

### 4. Vietnamese Legal Document Specialization

- **Article-based chunking:** `legal_chunk_article_based()` preserves Điều structure
- **Role detection:** giảng viên, nghiên cứu viên, kỹ sư
- **Rank detection:** chính, cao cấp
- **Legal entity extraction:** Điều, Khoản, Điểm, Chương, Phụ lục
- **Cross-reference graph:** Legal document knowledge graph

### 5. Performance Optimizations

- Parallel FAISS+BM25 search via ThreadPoolExecutor
- LRU caching for embeddings (5000 entries)
- TTL caching for rerank scores (30 min)
- Semantic cache with 0.88 similarity threshold
- Context compression (60% start, 30% end)

---

## Dependencies

**External:**
- `faiss` - Vector search
- `rank_bm25` - BM25 keyword search
- `sentence_transformers` - Embeddings
- `FlagEmbedding` - Reranker
- `llama_cpp` - LLM inference
- `networkx` - Graph operations
- `fastapi`, `uvicorn` - Web framework
- `psutil` - System metrics

---

## Notable Files for Modification

| Task | Files |
|------|-------|
| Add new route | `routes/*.py`, register in `index_and_run.py` |
| Modify RAG pipeline | `index_and_run.py`, `core/search.py` |
| Add prompt template | `prompts/*.yaml`, `core/prompt_manager.py` |
| Add intent | `config/intents.yaml`, `core/intent_classifier.py` |
| Add caching | `core/cache.py` |
| Modify chunking | `core/chunking.py` |

---

## Unresolved Questions

1. Root `conversation_memory.py` (486 LOC) vs `core/conversation_memory.py` (351 LOC) - duplication?
2. Some config values defined in both `index_and_run.py` and `core/config_values.py`
3. Graph RAG (`legal_graph.py`) integration status unclear

