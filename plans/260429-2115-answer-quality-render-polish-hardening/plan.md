---
title: Answer Quality Render Polish Hardening
description: Follow-up hard-mode plan to polish answer rendering, stream/final observability, legal reference preservation, and low-confidence retrieval after Qwen3 regression hardening.
status: in-progress
priority: P2
branch: master
tags: [rag, qwen3, frontend, streaming, retrieval, tests]
blockedBy: []
blocks: []
created: '2026-04-29T21:15:00+07:00'
createdBy: 'ck:plan --hard'
source: debug-report-follow-up
---

# Answer Quality Render Polish Hardening

## Overview

This plan addresses remaining non-blocking issues found after restart, hard reload, 10-query regression, and MHTML capture. The previous hardening plan passed technical gates, but residual quality risks remain in web presentation, stream/final divergence observability, legal reference cleanup, and low-confidence retrieval for sparse Vietnamese queries.

Scope is deliberately narrow. Do not redesign the RAG pipeline. Do not change model selection. Implement minimal frontend normalization, backend observability, targeted retrieval expansions, and stronger tests.

## Current Evidence

- Latest live regression: `plans/260429-2115-answer-quality-render-polish-hardening/reports/live-e2e-stream-results-260430-final.json`
- Latest browser verification: `plans/260429-1735-qwen3-answer-quality-regression-hardening/reports/browser-render-verification-260429.md`
- Latest MHTML: `plans/260429-1735-qwen3-answer-quality-regression-hardening/reports/browser-render-capture-260429.mhtml`
- Completed dependency plan: `plans/260429-1735-qwen3-answer-quality-regression-hardening/plan.md`

## Phases

| Phase | Name | Status | Primary Files | Tests |
|-------|------|--------|---------------|-------|
| 1 | [Baseline Evidence and Test Harness](./phase-01-baseline-evidence-and-test-harness.md) | Completed | `tests/test_streaming_final_render.py`, reports | Artifact/MHTML parser tests |
| 2 | [Frontend Markdown Structure Normalization](./phase-02-frontend-markdown-structure-normalization.md) | Completed | `static/index.html`, `tests/test_streaming_final_render.py` | JS syntax + DOM structure tests |
| 3 | [DOM-Safe Highlight and Citation Cards](./phase-03-dom-safe-highlight-and-citation-cards.md) | Completed | `static/index.html`, `tests/test_streaming_final_render.py` | Highlight/citation fixture tests |
| 4 | [Streaming Final Change Observability](./phase-04-streaming-final-change-observability.md) | Completed | `routes/ask_streaming_handler.py`, `core/text_processing.py`, tests | Raw/clean/final bucket tests |
| 5 | [Retrieval and Legal Reference Hardening](./phase-05-retrieval-and-legal-reference-hardening.md) | Completed | `core/query.py`, `routes/ask.py`, `routes/ask_streaming_handler.py`, `core/text_processing.py` | Query expansion + Điều reference tests |
| 6 | [Final E2E Regression and Documentation](./phase-06-final-e2e-regression-and-documentation.md) | In Progress (6/8) | tests, reports, docs as needed | Unit, full pytest, live 10-query, MHTML |

## Progress Update - 2026-04-29

- Completed: implementation phases 1-5.
- Validation passed: Python compile for changed Python files; targeted pytest `75 passed, 1 skipped`; full pytest `495 passed, 2 skipped`.
- Review passed: code review re-check found no blockers.
- Live `/ask/stream` regression passed on `http://127.0.0.1:8008`: `10/10` completed, `0` placeholder/prompt-copy/citation-label/replacement-char/out-of-range/collapsed-alpha/quality failures.
- Latest live reports: `reports/live-e2e-stream-results-260430-final.json` and `reports/live-e2e-stream-results-260430-final.md`.
- Remaining Phase 6 gate: browser/MHTML verification.

## Dependencies

- No unfinished plan blocks this plan.
- Completed predecessor: `260429-1735-qwen3-answer-quality-regression-hardening`.
- Related completed plans: `260429-1655-streaming-final-render-stability`, `260420-1450-fix-context-starvation`, `260420-0930-rag-accuracy-fixes`.

## Success Criteria

- Query 1 renders institution groups as headings/sections, not flat sibling bullets.
- Query 3 renders `a)/b)/c)/d)` condition lines as separate readable list items.
- No nested `.highlight-term .highlight-term` in rendered DOM.
- Citation cards preserve original citation numbers after filtering, including fallback/string citation cases.
- Stream/final reporting distinguishes raw-to-clean changes from clean-to-final semantic rewrites.
- Valid legal cross-reference such as `Điều 6 Nghị định số 40/2014/NĐ-CP` is not stripped when supported by context metadata/text.
- `thi lại` and `trưởng khoa` queries get targeted expansion without broad retrieval noise.
- Final verification includes unit tests, JS syntax, live 10-query regression, browser DOM/MHTML capture, and red-team review.

## Cook Handoff

Run implementation with:

```bash
/ck:cook D:\NCKH_2025\rag_vi_cpu_full\plans\260429-2115-answer-quality-render-polish-hardening\plan.md
```
