# Implementation Report - Qwen3 Answer Quality Regression Hardening

## Completed
- Created plan scaffold and post-restart evidence report.
- Removed placeholder citation instructions from `system_prompt_qwen3.txt` and `prompts/templates.yaml`.
- Added backend normalization for `[n1]`, `[n][1]`, and standalone `n [1]`.
- Fixed giảng viên duty filtering so legitimate duties mentioning học viên are retained.
- Tightened retrieval/context formatting for CNTT exemption, retake, exam eligibility, and multi-institution condition queries.
- Added frontend display guard for leftover placeholders and orphan citation-only paragraphs.
- Added regression tests for prompt contract, normalization, context completeness, and frontend guards.
- Ran live `/ask/stream` E2E regression on the 10-query set and saved debug sessions `1777468853278..1777469091406`.
- Verified browser rendering through Chrome CDP and saved MHTML capture.

## Verification
- `python -m py_compile core\search.py core\text_processing.py routes\ask_streaming_handler.py routes\ask.py core\context.py` passed.
- `python -m pytest tests\test_search.py tests\test_quality_fixes_r3.py tests\test_streaming_final_render.py tests\test_context_dedup.py -q` passed: `79 passed`.
- `python -m pytest tests -q` passed: `485 passed, 1 skipped, 1 warning`.
- Inline JavaScript extracted from `static/index.html` passed `node --check`.
- Live `/ask/stream` regression passed: 10/10 completed, 0 placeholder/citation-label/replacement-char/out-of-range/quality failures.
- Browser render verification passed: 10 assistant bubbles, 0 DOM/source-card failures.
- Saved MHTML parser check passed: 10 assistant bubbles, 0 placeholder, 0 standalone `n`, 0 citation-only paragraphs.

## Pending
- None.

## Docs Impact
- Minor: updated changelog and roadmap with the Qwen3 answer quality hardening note.

## Unresolved Questions
- None.
