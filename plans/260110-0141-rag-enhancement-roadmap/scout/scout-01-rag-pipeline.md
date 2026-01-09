# Scout Report: RAG Pipeline Files

**Date:** 2026-01-10
**Target:** RAG pipeline implementation files

---

## Key Files Summary

### Entry Point
| File | Line | Function | Description |
|------|------|----------|-------------|
| `index_and_run.py` | 720 | `hybrid_search()` | FAISS semantic + BM25 keyword search |
| `index_and_run.py` | 955 | `rerank_passages()` | BGE cross-encoder, min_score=0.15 |
| `index_and_run.py` | 704 | `format_context_with_token_limit()` | Context formatting (12000 tokens) |
| `index_and_run.py` | 709 | `reorder_context()` | Lost-in-Middle reordering |
| `index_and_run.py` | 1022 | `decompose_query()` | Query decomposition for multi-hop |
| `index_and_run.py` | 1032 | `multi_hop_context()` | Multi-hop reasoning |

### Core Modules
| File | Key Functions |
|------|---------------|
| `core/search.py` | `format_context_with_token_limit()`, `calculate_hybrid_score()`, `apply_role_rank_boost()` |
| `core/context.py` | `filter_context_by_query_intent()`, `validate_citations_against_query()` |
| `core/query.py` | `expand_query()` (LRU cached), `decompose_query()`, `detect_role_from_query()` |
| `core/rag_context.py` | `RAGContext` singleton - DI container |
| `core/config_values.py` | `RAGConfig` singleton - all config values |
| `core/constants.py` | `RE_ARTICLE`, `NEONODES` patterns |

### Routes
| File | Purpose |
|------|---------|
| `routes/ask.py` | `/ask`, `/ask/stream` endpoints |
| `routes/state.py` | `AppState` singleton for router DI |

---

## Current Config Values

| Setting | Value | Location |
|---------|-------|----------|
| `HYBRID_ALPHA` | 0.9 | 90% FAISS, 10% BM25 |
| `BM25_BOOST` | 0.7 | BM25 boost factor |
| `HYBRID_POOL` | 60 | Candidate pool size |
| `TOP_K_DEFAULT` | 5 | Default results |
| `MIN_RERANK_SCORE` | 0.15 | Rerank threshold |
| `MAX_CONTEXT_TOKENS` | 12000 | Token limit |

## Feature Flags (app_config.py)
- `use_hybrid_search`: True
- `use_reranker`: True
- `multi_hop_enabled`: False

## Legal Patterns (constants.py)
```python
RE_ARTICLE = re.compile(r"(?m)^Điều\s+(\d+)\.")
NEONODES = ["Điều", "Khoản", "Điểm", "Phụ lục", "Chương"]
```

---

## RAG Pipeline Flow

```
Query → expand_query() → hybrid_search() → rerank_passages()
      → filter_context_by_query_intent() → format_context_with_token_limit()
      → reorder_context() → LLM generation
```

## Integration Points for Enhancements

1. **RAG Fusion**: Insert after `expand_query()`, before `hybrid_search()`
2. **RRF Merge**: New function after parallel `hybrid_search()` calls
3. **CRAG Eval**: Insert after `rerank_passages()`, before context formatting
4. **Graph RAG**: Parallel retrieval source alongside FAISS/BM25

---

## Unresolved
1. `.env` file overrides for default values?
2. `canon_qa.csv` usage with 0.85 threshold?
