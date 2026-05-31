---
phase: 04
title: "Confidence-Based Retrieval Retry"
status: complete
priority: P1
effort: 1.5d
dependencies: [phase-02, phase-03]
---

# Confidence-Based Retrieval Retry

## Context Links

- Retrieval: `routes/ask_pipeline.py`, `core/pipeline_executor.py`
- Low confidence: `routes/ask_pipeline.py::_is_very_low_confidence_context`
- Config: `core/config_values.py`

## Overview

When first retrieval is weak, retry with a safer alternate retrieval profile
instead of sending bad context to LLM.

## Key Insights

- Current low-confidence guard can return not-found, but does not fully explore
  alternate retrieval profiles.
- Retry must be selective; global retry hurts latency.

## Requirements

- Functional:
  - Detect weak retrieval using rerank score, empty context, article mismatch
    when eval case provides expected refs, or low-confidence flag.
  - Retry once with profile based on query class:
    - legal exact: lower alpha / stronger BM25 / larger pool.
    - semantic broad: higher alpha / larger pool.
    - comparison: larger top_k/max_passages.
  - Track retry metadata in debug/response metrics.
  - If retry still weak, return not-found for answerable-unknown cases.
- Non-functional:
  - Max one retry by default.
  - Config flags for rollback.

## Architecture

```text
first retrieval -> score confidence
  high: continue
  low: choose retry profile -> second retrieval
    better: continue with second context
    weak: not-found fallback
```

## Related Code Files

- Modify: `routes/ask_pipeline.py`
- Modify: `core/query.py` for profile classification if needed
- Modify: `core/config_values.py`
- Create: `tests/test_retrieval_confidence_retry.py`
- Update: eval runner to record retry count

## Implementation Steps

1. Red test: low top score triggers second `state.hybrid_search` call.
2. Red test: high confidence does not retry.
3. Red test: retry metadata includes reason/profile.
4. Implement confidence scorer as pure helper.
5. Implement retry profile selector.
6. Wire into `_do_retrieval` without changing public API.
7. Run eval and latency comparison.

## Todo List

- [x] Red tests for scorer.
- [x] Red tests for retry/no-retry call counts.
- [x] Implement helper functions.
- [x] Add config flags.
- [x] Record metrics.
- [x] Validate with golden eval.

## Tests

```bash
pytest tests/test_retrieval_confidence_retry.py -v
pytest tests/test_ask_pipeline*.py tests/test_retrieval.py -v
python scripts/run_rag_accuracy_eval.py --mode retrieval --output-dir plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/reports
```

## Success Criteria

- Low-confidence cases improve or return not-found.
- High-confidence cases unchanged.
- Added p95 latency only on retry path.

## Validation

- Golden retrieval default-off report: `reports/rag-accuracy-eval-260531-195121.json`
  - `article_hit=0.8421`, `citation_valid=0.8421`, `errors=0`,
    `retrieval_retry_count=0`.
- Focused tests:
  - `pytest tests/test_retrieval_confidence_retry.py tests/test_rag_accuracy_eval_runner.py -v`
    -> 17 passed.
- Regression:
  - `pytest tests/test_retrieval_confidence_retry.py tests/test_intent_alpha_reaches_live_retrieval.py tests/test_quality_fixes_r2.py tests/test_quality_fixes_r3.py tests/test_rag_accuracy_eval_runner.py tests/test_retrieval.py tests/test_ask_validation.py tests/test_ask_routing_integration.py -v`
    -> 125 passed.
- Compile:
  - `py_compile` passed for `routes/ask_pipeline.py`, `routes/ask.py`,
    `routes/ask_streaming_handler.py`, eval runner, config, and tests.
- Review:
  - Code reviewer re-review status: `DONE`, no blockers.

## Risk Assessment

- Retry can pick worse context. Mitigation: compare confidence and keep better
  context, not blindly second result.

## Security Considerations

- Do not expose internal scores unless debug/admin mode.
- Avoid leaking raw exception details in retry metadata.

## Next Steps

Phase 5 adds query expansion only for retry/complex cases.
