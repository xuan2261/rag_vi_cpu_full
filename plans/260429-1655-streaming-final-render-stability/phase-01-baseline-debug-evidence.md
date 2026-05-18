---
phase: 1
title: Baseline Debug Evidence
status: completed
priority: P1
effort: 1h
---

# Phase 1: Baseline Debug Evidence

## Overview

Capture the current failure modes from saved debug sessions and the browser MHTML capture so later fixes are measurable without live LLM calls.

## Implementation Steps

1. Parse the latest 10 debug sessions and record query, final answer, citation count, context count, and timing.
2. Parse the MHTML capture and record assistant bubble DOM shape, citation refs, and source-card counts.
3. Save findings to `reports/debug-analysis-260429-streaming-final-render.md`.
4. Add artifact-based tests that skip gracefully if local debug/MHTML files are absent.

## Success Criteria

- [x] Report exists and lists all 10 regression queries.
- [x] Tests can extract latest debug query labels.
- [x] Tests can extract 10 assistant bubbles from MHTML when present.
