---
title: "Cleanup Dead Code & Refactor God Files"
description: "Xóa ~3,582 LOC dead code, tách index_and_run.py (1634→300 LOC) và routes/ask.py (1339→400 LOC)"
status: pending
priority: P1
effort: 6h
branch: master
tags: [refactor, tech-debt, cleanup]
created: 2026-02-12
---

# Cleanup Dead Code & Refactor God Files

## Overview

Dựa trên phân tích toàn diện ([brainstormer report](../reports/brainstormer-260212-0813-comprehensive-project-analysis.md)), dự án có 3 vấn đề chính:
1. **8 dead files** ở root (~3,582 LOC, 14% codebase) không ai import
2. **God file** `index_and_run.py` (1634 LOC, gấp 8x guideline 200 LOC)
3. **Fat router** `routes/ask.py` (1339 LOC, gấp 6.7x guideline)
4. **File rác** (`nul`, `" - Copy.env"`, `.coverage`, backup files)

## Phases

| # | Phase | Status | Effort | Risk | Link |
|---|-------|--------|--------|------|------|
| 1 | Cleanup dead code & junk files | Pending | 1h | Low | [phase-01](./phase-01-cleanup-dead-code-and-junk-files.md) |
| 2 | Tách index_and_run.py | Pending | 2.5h | Medium | [phase-02](./phase-02-split-index-and-run-god-file.md) |
| 3 | Tách routes/ask.py | Pending | 1.5h | Medium | [phase-03](./phase-03-split-routes-ask-fat-router.md) |
| 4 | Test & validate | Pending | 1h | Low | [phase-04](./phase-04-test-validate-and-docs-update.md) |

## Dependencies

```
Phase 1 (cleanup) → Phase 2 (split index_and_run)
                  → Phase 3 (split routes/ask) [after Phase 2]
                  → Phase 4 (test & validate) [after Phase 2+3]
```

## Key Constraints

- Giữ nguyên mọi API endpoint + behavior
- Không thay đổi test expectations
- `pytest tests/ -v` phải pass 100% sau mỗi phase
- Không thêm dependencies mới
