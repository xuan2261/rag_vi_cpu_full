---
phase: 2
title: Backend Final Answer Contract
status: completed
priority: P1
effort: 3h
---

# Phase 2: Backend Final Answer Contract

## Overview

Make backend streaming finalization preserve valid streamed Markdown while normalizing only citation, echo, and source-scope errors.

## Implementation Steps

1. Split finalization into raw stream, cleaned answer, final answer, and normalization actions.
2. Normalize leading citations to the end of the sentence.
3. Convert bracket-numbered lines into bullets when `[1]`, `[2]`, etc. are sequence markers.
4. Clamp out-of-range citations to available sources.
5. Remove question echo heading and preserve `trưởng khoa` source scope.
6. Add debug fields for raw, cleaned, final answer, and normalization actions.

## Success Criteria

- [x] Valid Markdown list structure survives finalization.
- [x] No final answer contains citation refs outside `1..len(ctx_items)`.
- [x] `trưởng khoa` answers do not overstate source scope.
