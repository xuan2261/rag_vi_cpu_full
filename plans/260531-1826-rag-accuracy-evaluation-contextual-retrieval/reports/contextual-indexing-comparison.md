# Contextual Indexing Comparison

Date: 2026-05-31

## Inputs

- Baseline: `rag-accuracy-eval-260531-191213.json`
- Contextual raw-first: `rag-accuracy-eval-260531-194038.json`
- Temp index: `reports/contextual-index/`
- Flags:
  - `CONTEXTUAL_INDEXING_ENABLED=1`
  - `CONTEXTUAL_RERANKING_ENABLED=0`

## Summary

| Metric | Baseline | Contextual raw-first | Delta |
|---|---:|---:|---:|
| cases | 22 | 22 | 0 |
| answerable_cases | 19 | 19 | 0 |
| negative_cases | 3 | 3 | 0 |
| errors | 0 | 0 | 0 |
| top1_source_hit | 1.0 | 1.0 | 0 |
| top3_source_hit | 1.0 | 1.0 | 0 |
| article_hit | 0.8421 | 0.8421 | 0 |
| citation_valid | 0.8421 | 0.8421 | 0 |
| must_contain_pass | 0.8421 | 0.8421 | 0 |
| must_not_contain_pass | 0.6316 | 0.6316 | 0 |
| not_found_pass | 1.0 | 1.0 | 0 |

## Decision

Contextual indexing is acceptable behind `CONTEXTUAL_INDEXING_ENABLED`.
Raw content stays first in `index_text`, with metadata appended, because prior
metadata-header-first trials reduced `article_hit` to 0.7895.

Reranker remains raw-text by default. Contextual reranking stays behind
`CONTEXTUAL_RERANKING_ENABLED` because contextual rerank text did not improve
the golden retrieval metric during this phase.

## Verification

- `pytest tests/test_contextual_indexing.py tests/test_rag_accuracy_golden_schema.py tests/test_rag_accuracy_eval_runner.py -v` -> 20 passed.
- `pytest tests/test_search.py tests/test_retrieval.py tests/test_context_dedup.py -v` -> 76 passed.
- `py_compile` passed for changed eval/index/retrieval files.

## Unresolved Questions

- None.
