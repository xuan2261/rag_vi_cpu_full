---
phase: 1
title: Post-Restart Evidence
status: completed
priority: P1
effort: "0.5h"
---

# Phase 1: Post-Restart Evidence

## Overview
Capture the regression surface after restart: debug sessions, MHTML DOM, source cards, placeholder citations, and missing facts.

## Requirements
- Functional: record all 10 regression queries and known failures.
- Non-functional: no live LLM dependency in tests.

## Architecture
Saved debug JSON and MHTML artifacts provide deterministic evidence. The diagnostic report stays project-local under this plan directory.

## Related Code Files
- Create: `plans/260429-1735-qwen3-answer-quality-regression-hardening/reports/post-restart-debug-analysis-260429.md`
- Modify: `tests/test_streaming_final_render.py`

## Implementation Steps
1. Parse latest 10 debug sessions from `debug/`.
2. Parse MHTML assistant bubbles and source cards.
3. Record root causes and fix mapping.
4. Add regression tests that normalize latest debug answers without live LLM calls.

## Success Criteria
- [x] Report created.
- [x] Latest debug sessions cover all 10 expected queries.
- [x] Regression test validates normalized debug answers have no placeholder citations.

## Risk Assessment
Saved MHTML still reflects pre-fix browser output. Use it as baseline evidence, not completion evidence.
