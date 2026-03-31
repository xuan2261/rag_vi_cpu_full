# Full System Test Report

**Date:** 2026-02-08 14:10
**Branch:** master
**Python:** 3.11.5 | pytest 9.0.2
**Duration:** 2.51s

## Test Results Overview

| Metric | Value |
|--------|-------|
| Collected | 308 |
| Passed | 306 |
| Skipped | 2 |
| Failed | 0 |
| Errors | 0 |

**Status: ALL TESTS PASSING**

## Test Files Summary (16 files)

| File | Tests | Status |
|------|-------|--------|
| test_ask_validation.py | 23 | All passed |
| test_compliance.py | 22 | All passed |
| test_config_values.py | 15 | All passed |
| test_conversation_memory.py | 18 | All passed |
| test_crag_evaluation.py | 11 | All passed |
| test_intent_classifier.py | 15 | All passed |
| test_langchain_adapter.py | 19 (2 skipped) | All passed |
| test_legal_graph.py | 22 | All passed |
| test_prompt_manager.py | 16 | All passed |
| test_rag_context.py | 28 | All passed |
| test_response_validator.py | 14 | All passed |
| test_retrieval.py | 17 | All passed |
| test_role_rank.py | 26 | All passed |
| test_rrf_fusion.py | 10 | All passed |
| test_search.py | 16 | All passed |
| test_semantic_router.py | 9 | All passed |

## Skipped Tests (2)

Both in `test_langchain_adapter.py` -- skipped because LangChain package not installed in test env:
- `TestLangChainIntegration::test_langchain_retriever_creation`
- `TestLangChainIntegration::test_langchain_retriever_get_documents`

These are expected skips (conditional on optional dependency).

## Failed Tests

None.

## Performance

- Total execution: **2.51s** for 308 tests
- Average: ~8ms/test -- excellent performance
- No slow tests detected
- All tests self-contained, no external service dependencies

## Health Assessment

**HEALTHY** -- System is in excellent shape:
- 100% pass rate (excluding expected skips)
- Fast execution time
- Comprehensive coverage across all major modules:
  - Core RAG pipeline (search, retrieval, context formatting)
  - Configuration management (singleton, env parsing)
  - Conversation memory (sessions, eviction, serialization)
  - CRAG evaluation (relevance grading, query rewrite)
  - Intent classification & semantic routing
  - LangChain adapter (with graceful skip for optional dep)
  - Legal graph RAG (entity extraction, persistence)
  - Prompt management (templates, YAML loading)
  - Response validation (citations, hallucination detection)
  - Role/rank detection (Vietnamese academic titles)
  - RRF fusion (score calculation, deduplication)
  - Compliance (meta-text removal, formatting)

## Recommendations

1. **No action required** -- all tests pass
2. Consider adding coverage measurement (`pytest --cov`) to quantify line/branch coverage
3. The 2 skipped LangChain tests are acceptable as optional-dependency conditional skips
