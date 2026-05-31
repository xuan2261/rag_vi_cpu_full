# CRAG Lite Validator Feedback Validation

Date: 2026-05-31

## Implementation

- Added `validate_response_with_feedback()` while preserving the existing
  `validate_and_retry_response()` string-only contract.
- High hallucination, low groundedness, missing citations, false not-found,
  echo, and out-of-context article references now trigger bounded retry or
  fallback.
- Sync and streaming responses expose bounded public validation metadata:
  `attempted`, `final_action`, `reasons`, `grounded`.
- Streaming buffers generated content until validation completes; if retry or
  fallback occurs, only the final validated answer is emitted as content.
- Cache hit/write paths strip debug metadata and normalize validation/retry
  metadata to prevent stale internal score/path leakage.
- Eval runner records validator fields through `validator_action` and
  `validator_retry_count`.

## Verification

- `pytest tests/test_crag_lite_validator_feedback.py -v`
  -> 8 passed.
- `pytest tests/test_crag_lite_validator_feedback.py tests/test_rag_accuracy_eval_runner.py tests/test_response_validator.py tests/test_groundedness_wired_into_validate.py -v`
  -> 40 passed.
- `pytest tests/test_crag_lite_validator_feedback.py tests/test_response_validator.py tests/test_streaming_final_render.py tests/test_groundedness_wired_into_validate.py tests/test_quality_fixes_r3.py tests/test_rag_accuracy_eval_runner.py tests/test_backward_compat_imports.py tests/test_module_all_lists.py tests/test_code_review_fixes_phase1.py -v`
  -> 110 passed, 2 skipped.
- `py_compile` passed for changed Phase 6 files.
- Answer eval dry-run:
  `python scripts/run_rag_accuracy_eval.py --mode answer --dry-run --tag legal --output-dir plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/reports`
  -> selected 9 cases, no report written.

## Review

- Initial review found streaming pre-validation chunk leakage and cached debug
  leakage.
- Fixes added buffering, cache normalization, and regression tests.
- Final narrow review found no code defect in the cache/debug fix. Remaining
  note: `tests/test_crag_lite_validator_feedback.py` is a new untracked file
  and must be included when committing.

## Unresolved Questions

- Live answer eval was not run because no `/ask` server endpoint was confirmed
  running.
