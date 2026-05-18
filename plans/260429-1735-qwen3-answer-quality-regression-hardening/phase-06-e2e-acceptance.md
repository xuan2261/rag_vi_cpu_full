---
phase: 6
title: E2E Acceptance
status: completed
priority: P1
effort: "manual"
---

# Phase 6: E2E Acceptance

## Overview
Run live browser/server acceptance after restarting the RAG server. This phase is complete against the live server on `http://127.0.0.1:8008`.

## Requirements
- Functional: rerun the 10-query regression set through `/ask/stream` and save fresh debug/MHTML.
- Non-functional: mark complete only with live API, browser render, and source-card evidence.

## Architecture
Live verification used the running server plus Chrome CDP. API behavior was validated through `/ask/stream`; frontend behavior was validated by rendering the accepted live answers through `createMessage()` and `formatAssistantAnswer()`.

## Related Code Files
- Read: `debug/debug_session_debug_1777468853278.json` through `debug/debug_session_debug_1777469091406.json`
- Read: `plans/260429-1735-qwen3-answer-quality-regression-hardening/reports/live-e2e-stream-results-260429.json`
- Create: `plans/260429-1735-qwen3-answer-quality-regression-hardening/reports/browser-render-capture-260429.mhtml`
- Create: `plans/260429-1735-qwen3-answer-quality-regression-hardening/reports/browser-render-verification-260429.md`

## Implementation Steps
1. Confirm live server is reachable on `http://127.0.0.1:8008/` and `/api/v1/health`.
2. Run the 10 regression queries through `/ask/stream`.
3. Save fresh debug sessions and live E2E JSON/Markdown report.
4. Render the 10 final answers in Chrome via frontend message renderer.
5. Capture MHTML and DOM/source-card metrics.
6. Confirm no `[n]`, no `[n1]`, no standalone `n`, no citation-only paragraph, and no invalid source cards.

## Success Criteria
- [x] `http://127.0.0.1:8008/` and `/api/v1/health` respond.
- [x] Live `/ask/stream` regression completed 10/10 with 0 quality failures.
- [x] New MHTML has 10 assistant bubbles and no placeholder citations.
- [x] Source card count equals used valid numeric refs for all 10 answers.
- [x] Acceptance matrix in `plan.md` is satisfied.

## Risk Assessment
Residual live-model risk is covered by saved debug sessions, live E2E report, and Chrome-rendered MHTML. Remaining risk is limited to future prompt/model drift after another restart or configuration change.

## Verification
- `python -m py_compile core\search.py core\text_processing.py routes\ask_streaming_handler.py routes\ask.py core\context.py` passed.
- Target pytest subset passed: `79 passed`.
- Full pytest suite passed: `485 passed, 1 skipped, 1 warning`.
- Browser render verification passed: `10 assistant bubbles`, `0 failures`.
- Saved MHTML parser check passed: `10 assistant bubbles`, `0 placeholders`, `0 citation-only paragraphs`.

## Unresolved Questions
- None.
