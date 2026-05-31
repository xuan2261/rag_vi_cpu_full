# Selective Query Expansion Validation

Date: 2026-05-31

## Implementation

- Added default-off selective expansion flags:
  - `SELECTIVE_QUERY_EXPANSION_ENABLED=0`
  - `SELECTIVE_QUERY_EXPANSION_MAX_VARIANTS=2`
- Generated variants are rule-based, prompt-safe, cached by normalized query +
  profile/model key, and clamped to max 2 variants.
- Variants are used only in the Phase 4 low-confidence retry path and only for
  retrieval/RRF fusion, never as answer evidence.
- HyDE remains deferred; no public HyDE flag is exposed without a real consumer.

## Verification

- `pytest tests/test_selective_query_expansion.py tests/test_retrieval_confidence_retry.py tests/test_rag_accuracy_eval_runner.py -v`
  -> 22 passed.
- `pytest tests/test_selective_query_expansion.py tests/test_retrieval_confidence_retry.py tests/test_rag_accuracy_eval_runner.py tests/test_rrf_fusion.py tests/test_search.py tests/test_retrieval.py -v`
  -> 94 passed.
- `py_compile` passed for changed Phase 5 files.
- Tester status: `DONE`.
- Reviewer concerns fixed and rechecked locally.

## Eval

- Report: `rag-accuracy-eval-260531-200243.json`
- Mode: retrieval, tag `paraphrase`, flags default-off.
- Result:
  - `cases=1`
  - `errors=0`
  - `article_hit=1.0`
  - `citation_valid=1.0`
  - `query_expansion_count=0`

## Unresolved Questions

- None.
