---
phase: 4
title: Retrieval Context Completeness
status: completed
priority: P1
effort: "1.5h"
---

# Phase 4: Retrieval Context Completeness

## Overview
Fix query-aware context selection so the LLM sees complete and relevant facts before generation.

## Requirements
- Functional: keep enough a/b/c/d condition facts; narrow CNTT, thi lại, and exam eligibility contexts.
- Non-functional: preserve Qwen3 3-passage cap unless a future performance plan changes it.

## Architecture
Retrieval uses query-specific subsection selection plus compact condition-section preservation. Article dedup now prefers continuation chunks containing `2. Điều kiện cần có` for condition queries.

## Related Code Files
- Modify: `core/search.py`
- Modify: `core/context.py`
- Modify: `routes/ask.py`
- Modify: `tests/test_search.py`
- Modify: `tests/test_context_dedup.py`

## Implementation Steps
1. Add compact condition subsection extraction that preserves a/b/c/d headings.
2. Treat `không cần điều kiện CNTT` as a CNTT exemption query.
3. Select Điều 9 khoản 2 for `thi lại`.
4. Select Điều 9 khoản 3a for `không đủ điều kiện dự thi`.
5. Prefer condition continuation chunks during article-level dedup.

## Success Criteria
- [x] Condition context keeps `Ngoại ngữ` and `Thành tích`.
- [x] Khởi đầu/giảng viên chính context can fit three institution groups.
- [x] CNTT exemption no longer includes Điều 13 Kỹ sư.
- [x] Retake and eligibility context tests pass.

## Risk Assessment
Over-filtering can hide useful context. Mitigation: rules are limited to exact noisy query classes and covered by regression tests.
