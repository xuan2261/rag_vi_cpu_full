# Final RAG Accuracy Upgrade Report

Date: 2026-05-31

## Scope Completed

- Golden eval catalog/schema and offline eval runner.
- Contextual indexing helpers and default-off contextual reranking.
- Confidence-based retrieval retry and selective query expansion behind flags.
- CRAG-lite validator feedback loop with bounded retry/fallback metadata.
- LightRAG pilot gate, isolated from production `/ask`.
- Rollout docs, changelog, roadmap, and rollback notes.

## Metrics

| Run | Cases | Errors | Article Hit | Citation Valid | Not Found |
|---|---:|---:|---:|---:|---:|
| Baseline `rag-accuracy-eval-260531-191213` | 22 | 0 | 0.8421 | 0.8421 | 1.0 |
| Current `rag-accuracy-eval-260531-212854` | 22 | 0 | 0.8421 | 0.8421 | 1.0 |

Result: retrieval baseline preserved. Default-off features did not regress the
golden retrieval set.

## Validation

- Phase-targeted tests:
  `pytest tests/test_rag_accuracy_golden_schema.py tests/test_rag_accuracy_eval_runner.py tests/test_contextual_indexing.py tests/test_retrieval_confidence_retry.py tests/test_selective_query_expansion.py tests/test_crag_lite_validator_feedback.py tests/test_lightrag_pilot_gate.py -v`
  -> 42 passed.
- Full test suite:
  `pytest tests/ -v`
  -> 1577 passed, 70 skipped, 63 deselected.
- Retrieval eval:
  `python scripts/run_rag_accuracy_eval.py --mode retrieval --output-dir plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/reports`
  -> `rag-accuracy-eval-260531-212854.json`, 0 errors.
- Answer eval smoke:
  dry-run selected 9 legal cases; live answer eval not run because no `/ask`
  server endpoint was confirmed running.

## Rollout

Default production behavior is conservative:

- `CONTEXTUAL_INDEXING_ENABLED=0`
- `CONTEXTUAL_RERANKING_ENABLED=0`
- `RETRIEVAL_RETRY_ENABLED=0`
- `SELECTIVE_QUERY_EXPANSION_ENABLED=0`

Enable one flag group at a time and compare with the golden eval runner before
leaving it on.

## Rollback

- Set all four rollout flags above to `0`.
- If contextual indexing had been enabled, rebuild the affected KB index after
  disabling `CONTEXTUAL_INDEXING_ENABLED`.
- Clear response cache if cached validation/retry metadata needs immediate
  removal.

## Follow-Up

- LightRAG gate recommends a separate pilot based on graph-relevant failures:
  `starter_lecturer_time`, `senior_lecturer_rank`.
- Do not integrate LightRAG into production without a separate approved plan and
  metrics beating the current baseline.

## Unresolved Questions

- Awaiting explicit approval before starting any LightRAG pilot implementation.
