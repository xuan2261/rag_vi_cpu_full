# Phase 5: Test Coverage for Core Modules

**Priority:** HIGH | **Effort:** 8-12h | **Status:** pending
**Deps:** After Phase 1, 3, 4 (test the fixed code)

---

## Overview

Thêm unit tests cho 6 core modules quan trọng nhất hiện không có test. Target: tăng module coverage từ 26% lên 60%+.

## Current Coverage

### Modules CÓ test (12/46 = 26%)
`config_values`, `rag_context`, `search`, `compliance`, `retrieval`, `role_rank`, `rrf_fusion`, `crag_evaluation`, `legal_graph`, `prompt_manager`, `conversation_memory`, `langchain_adapter`, `semantic_router`, `intent_classifier`, `response_validator`

### Modules KHÔNG có test - Ưu tiên CAO
| Module | LOC | Rủi ro | Test Priority |
|--------|-----|--------|---------------|
| `cache.py` | 541 | Performance trực tiếp | **P0** |
| `pipeline_executor.py` | 412 | Logic RAG chính | **P0** |
| `context.py` | 383 | Context cho LLM | **P1** |
| `query.py` | 323 | Xử lý query | **P1** |
| `kb_manager.py` | 594 | CRUD KB | **P1** |
| `chunking.py` | 265 | Retrieval quality | **P2** |

---

## Task 5.1: Test `core/cache.py` (P0)

### Test File: `tests/test_cache.py`
### Target: 15-20 tests

```python
# Key test cases:
class TestRAGCache:
    def setup_method(self):
        reset_cache()  # Reset singleton

    # Exact cache
    def test_exact_cache_set_get(self): ...
    def test_exact_cache_miss(self): ...
    def test_exact_cache_ttl_expiry(self): ...
    def test_exact_cache_lru_eviction(self): ...

    # Semantic cache
    def test_semantic_cache_hit_above_threshold(self): ...
    def test_semantic_cache_miss_below_threshold(self): ...

    # Embedding cache
    def test_embedding_cache_stores_vectors(self): ...
    def test_embedding_cache_lru_size_limit(self): ...

    # Rerank cache
    def test_rerank_cache_key_generation(self): ...
    def test_rerank_cache_hit(self): ...

    # Cache stats
    def test_cache_stats_tracking(self): ...
    def test_cache_clear(self): ...

    # Thread safety
    def test_concurrent_cache_access(self): ...

    # Singleton
    def test_get_cache_singleton(self): ...
    def test_reset_cache(self): ...
```

---

## Task 5.2: Test `core/pipeline_executor.py` (P0)

### Test File: `tests/test_pipeline_executor.py`
### Target: 12-15 tests

```python
# Key test cases - use mocks for heavy dependencies (LLM, FAISS)
class TestPipelineExecutor:
    # Hybrid search wrapper
    def test_hybrid_search_wrapper_calls_search(self): ...
    def test_hybrid_search_wrapper_default_params(self): ...
    def test_hybrid_search_wrapper_custom_alpha(self): ...

    # Rerank wrapper
    def test_rerank_passages_wrapper(self): ...
    def test_rerank_empty_passages(self): ...
    def test_rerank_min_passages_guarantee(self): ...

    # Context formatting
    def test_format_context_basic(self): ...
    def test_format_context_token_limit(self): ...
    def test_format_context_dedup(self): ...

    # Full pipeline
    def test_execute_pipeline_integration(self): ...  # with mocked deps
    def test_execute_pipeline_error_handling(self): ...

    # Edge cases
    def test_empty_query(self): ...
    def test_no_results_found(self): ...
```

---

## Task 5.3: Test `core/context.py` (P1)

### Test File: `tests/test_context.py`
### Target: 10-12 tests

```python
class TestContext:
    # Context filtering
    def test_filter_context_by_intent(self): ...
    def test_filter_context_legal_intent(self): ...
    def test_filter_context_max_chars(self): ...

    # Context formatting
    def test_format_passages_with_citations(self): ...
    def test_format_passages_dedup(self): ...
    def test_format_passages_max_total_chars(self): ...

    # Token limiting
    def test_context_token_limit(self): ...
    def test_context_empty_passages(self): ...

    # Vietnamese specific
    def test_vietnamese_text_handling(self): ...
    def test_unicode_normalization(self): ...
```

---

## Task 5.4: Test `core/query.py` (P1)

### Test File: `tests/test_query.py`
### Target: 10-12 tests

```python
class TestQuery:
    # Query normalization
    def test_normalize_query_whitespace(self): ...
    def test_normalize_query_vietnamese_diacritics(self): ...

    # Query expansion
    def test_expand_query_synonyms(self): ...
    def test_expand_query_legal_terms(self): ...

    # Role detection
    def test_detect_user_role(self): ...
    def test_detect_admin_role(self): ...

    # Intent detection
    def test_detect_legal_intent(self): ...
    def test_detect_technical_intent(self): ...
    def test_detect_general_intent(self): ...

    # Edge cases
    def test_empty_query(self): ...
    def test_very_long_query(self): ...
```

---

## Task 5.5: Test `core/kb_manager.py` (P1)

### Test File: `tests/test_kb_manager.py`
### Target: 12-15 tests

```python
class TestKBManager:
    def setup_method(self):
        # Use temp directory for test KBs
        self.temp_dir = tempfile.mkdtemp()

    # CRUD operations
    def test_list_knowledge_bases(self): ...
    def test_get_kb_info(self): ...
    def test_create_kb(self): ...
    def test_delete_kb(self): ...

    # Metadata
    def test_get_kb_metadata(self): ...
    def test_update_kb_metadata(self): ...

    # Validation
    def test_invalid_kb_name_rejected(self): ...
    def test_path_traversal_prevented(self): ...

    # Documents
    def test_list_documents(self): ...
    def test_count_documents(self): ...

    # Edge cases
    def test_nonexistent_kb(self): ...
    def test_empty_kb(self): ...

    # Quality metrics
    def test_kb_quality_metrics(self): ...
```

---

## Task 5.6: Test `core/chunking.py` (P2)

### Test File: `tests/test_chunking.py`
### Target: 8-10 tests

```python
class TestChunking:
    # Legal chunking
    def test_legal_chunk_by_article(self): ...
    def test_legal_chunk_preserves_boundaries(self): ...
    def test_legal_chunk_handles_no_articles(self): ...

    # General chunking
    def test_chunk_by_size(self): ...
    def test_chunk_overlap_stride(self): ...

    # Edge cases
    def test_empty_text(self): ...
    def test_very_short_text(self): ...
    def test_unicode_text(self): ...

    # Vietnamese specific
    def test_vietnamese_legal_format(self): ...
```

---

## Testing Guidelines

### Mock Strategy
- **Mock:** LLM, FAISS index, Embedding model, Reranker (heavy external deps)
- **Real:** Text processing, config, caching logic, context formatting
- **Use `monkeypatch`** for env vars, not `unittest.mock.patch` where possible

### Singleton Reset Pattern
```python
def setup_method(self):
    """Reset singletons before each test"""
    from core.cache import reset_cache
    reset_cache()
```

### Test File Structure
```python
"""Tests for core/{module_name}.py"""
import pytest
from unittest.mock import MagicMock, patch

class Test{ClassName}:
    def setup_method(self):
        # Reset singletons, create temp dirs
        pass

    def teardown_method(self):
        # Cleanup temp files
        pass
```

---

## Verification

```bash
# Run all tests including new ones
pytest tests/ -v

# Run only new tests
pytest tests/test_cache.py tests/test_pipeline_executor.py tests/test_context.py tests/test_query.py tests/test_kb_manager.py tests/test_chunking.py -v

# Coverage report
pytest tests/ --cov=core --cov-report=term-missing
```

## Todo

- [ ] Create `tests/test_cache.py` (15-20 tests)
- [ ] Create `tests/test_pipeline_executor.py` (12-15 tests)
- [ ] Create `tests/test_context.py` (10-12 tests)
- [ ] Create `tests/test_query.py` (10-12 tests)
- [ ] Create `tests/test_kb_manager.py` (12-15 tests)
- [ ] Create `tests/test_chunking.py` (8-10 tests)
- [ ] Run `pytest tests/ -v` - all tests pass (old + new)
- [ ] Run coverage report - target 60%+ module coverage
