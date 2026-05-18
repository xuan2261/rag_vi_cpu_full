---
phase: 3
title: Backend Normalization Guard
status: completed
priority: P1
effort: "1h"
---

# Phase 3: Backend Normalization Guard

## Overview
Harden final-answer normalization so placeholder citations and object-filtering regressions are corrected before response completion.

## Requirements
- Functional: normalize `[n1]`, `[n][1]`, and `n [1]`; preserve legitimate giảng viên duties.
- Non-functional: no extra LLM rewrite pass.

## Architecture
`core.text_processing` preserves answer structure, normalizes placeholders, and only drops lines that truly belong to the wrong object section.

## Related Code Files
- Modify: `core/text_processing.py`
- Modify: `tests/test_quality_fixes_r3.py`

## Implementation Steps
1. Add placeholder citation normalizer.
2. Run it before and after citation-line merge.
3. Relax giảng viên object filtering so duty lines mentioning học viên are not dropped.
4. Add unit tests for placeholder cleanup and duty preservation.

## Success Criteria
- [x] Placeholder citation unit tests pass.
- [x] Giảng viên duty `Lập danh sách học viên không được dự thi...` is preserved.
- [x] Existing citation range and structure tests still pass.

## Risk Assessment
Normalizer could hide real model mistakes. Mitigation: record `normalized_placeholder_citations` in actions and keep tests for source-range validity.
