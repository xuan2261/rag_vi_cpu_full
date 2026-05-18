---
title: Streaming Final Render Stability & Web Answer Quality
description: ''
status: completed
priority: P2
branch: master
tags: []
blockedBy: []
blocks: []
created: '2026-04-29T09:59:28.738Z'
createdBy: 'ck:plan'
source: skill
---

# Streaming Final Render Stability & Web Answer Quality

## Overview

Fix final-answer instability where streaming output looks good but the completed web answer is compacted, misformatted, or uses invalid citation-like numbering.
The plan covers evidence capture, backend final-answer contract, frontend Markdown/citation rendering, retrieval tightening, and regression validation.

## Phases

| Phase | Name | Status |
|-------|------|--------|
| 1 | [Baseline Debug Evidence](./phase-01-baseline-debug-evidence.md) | Completed |
| 2 | [Backend Final Answer Contract](./phase-02-backend-final-answer-contract.md) | Completed |
| 3 | [Frontend Markdown Citation Rendering](./phase-03-frontend-markdown-citation-rendering.md) | Completed |
| 4 | [Retrieval Answer Quality Tightening](./phase-04-retrieval-answer-quality-tightening.md) | Completed |
| 5 | [E2E Acceptance](./phase-05-e2e-acceptance.md) | Completed |

## Dependencies

- Existing completed RAG plans do not block this plan.
- `260419-1412-qwen3-pipeline-optimization` overlaps in Qwen3 tuning but this plan is the narrower immediate quality fix.

## Evidence
- Baseline report: [debug-analysis-260429-streaming-final-render.md](./reports/debug-analysis-260429-streaming-final-render.md)
- Regression set: 10 latest debug queries from 2026-04-29 16:45-16:49.
