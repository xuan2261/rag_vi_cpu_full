# Confidence Retry Validation

Date: 2026-05-31

## Implementation

- Added rollback flags:
  - `RETRIEVAL_RETRY_ENABLED=0`
  - `RETRIEVAL_RETRY_MIN_SCORE=0.2`
  - `RETRIEVAL_RETRY_POOL_MULTIPLIER=1.5`
  - `RETRIEVAL_RETRY_TOP_K_MULTIPLIER=1.5`
- Retry runs at most once inside `_do_retrieval`.
- Retry context is selected only when the retry result reaches
  `high_confidence` and improves the first-pass score.
- If retry is still weak, metadata sets `exhausted=true`; sync and streaming
  paths return `low_confidence_not_found`.
- Public retry metadata hides internal scores. Full score metadata is available
  only in debug output.

## Verification

- `pytest tests/test_retrieval_confidence_retry.py tests/test_rag_accuracy_eval_runner.py -v`
  -> 17 passed.
- `pytest tests/test_retrieval_confidence_retry.py tests/test_intent_alpha_reaches_live_retrieval.py tests/test_quality_fixes_r2.py tests/test_quality_fixes_r3.py tests/test_rag_accuracy_eval_runner.py tests/test_retrieval.py tests/test_ask_validation.py tests/test_ask_routing_integration.py -v`
  -> 125 passed.
- `py_compile` passed for changed Phase 4 files.
- Code reviewer re-review: `DONE`, no blockers.

## Golden Eval

- Report: `rag-accuracy-eval-260531-195121.json`
- Flags: retry default off.
- Result:
  - `cases=22`
  - `errors=0`
  - `article_hit=0.8421`
  - `citation_valid=0.8421`
  - `not_found_pass=1.0`
  - `retrieval_retry_count=0`

## Unresolved Questions

- None.
