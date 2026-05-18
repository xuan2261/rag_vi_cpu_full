---
title: Qwen3 Answer Quality Regression Hardening
description: ''
status: completed
priority: P2
branch: master
tags: []
blockedBy: []
blocks: []
created: '2026-04-29T12:16:06.121Z'
createdBy: 'ck:plan'
source: skill
---

# Qwen3 Answer Quality Regression Hardening

## Overview

Hardening pass for Qwen3 answer regressions found after server restart and fresh MHTML capture. The implementation fixes placeholder citations, context truncation, noisy retrieval, and frontend defensive rendering while preserving existing API response shape.

## Phases

| Phase | Name | Status |
|-------|------|--------|
| 1 | [Post-Restart Evidence](./phase-01-post-restart-evidence.md) | Completed |
| 2 | [Prompt Citation Contract](./phase-02-prompt-citation-contract.md) | Completed |
| 3 | [Backend Normalization Guard](./phase-03-backend-normalization-guard.md) | Completed |
| 4 | [Retrieval Context Completeness](./phase-04-retrieval-context-completeness.md) | Completed |
| 5 | [Frontend Render Assertions](./phase-05-frontend-render-assertions.md) | Completed |
| 6 | [E2E Acceptance](./phase-06-e2e-acceptance.md) | Completed |

## Dependencies

- Prioritizes quality fixes before `plans/260419-1412-qwen3-pipeline-optimization/` because context-budget and prompt tuning there should build on the corrected answer contract.
- Evidence source: [post-restart-debug-analysis-260429.md](./reports/post-restart-debug-analysis-260429.md).
- Live E2E source: [live-e2e-stream-results-260429.md](./reports/live-e2e-stream-results-260429.md).
- Browser render source: [browser-render-verification-260429.md](./reports/browser-render-verification-260429.md).
- Red-team source: [red-team-260429.md](./reports/red-team-260429.md).

## Verification

- `python -m py_compile core\search.py core\text_processing.py routes\ask_streaming_handler.py routes\ask.py core\context.py` passed.
- `python -m pytest tests\test_search.py tests\test_quality_fixes_r3.py tests\test_streaming_final_render.py tests\test_context_dedup.py -q` passed: `79 passed`.
- `python -m pytest tests -q` passed: `485 passed, 1 skipped, 1 warning`.
- Inline JavaScript `node --check` passed.
- Live `/ask/stream` E2E on `http://127.0.0.1:8008`: 10/10 completed, 0 placeholder/citation/range/quality failures.
- Browser render via Chrome CDP: 10 assistant bubbles, 0 DOM/source-card failures, MHTML saved at `reports/browser-render-capture-260429.mhtml`.
