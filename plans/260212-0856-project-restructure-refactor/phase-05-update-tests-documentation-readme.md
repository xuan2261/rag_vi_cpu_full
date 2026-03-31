# Phase 5: Update Tests, Docs & README

**Priority:** P1 | **Effort:** Low | **Risk:** Very Low

---

## Context

- [Overview Plan](project-restructure-overview-plan.md)
- Depends on: Phase 4 completed (all refactoring done)

## Overview

Cập nhật documentation và tests để phản ánh cấu trúc mới sau 4 phases refactoring.

## Implementation Steps

### Step 1: Update README.md

1. Cập nhật "Cấu Trúc Dự Án" section:
   - Bỏ 5 root orphan files
   - Cập nhật `core/` listing (thêm rag_logger, rag_debugger, kb_manager, model_performance_tracker)
   - Cập nhật LOC counts
   - Ghi chú config source of truth

2. Cập nhật version nếu cần

### Step 2: Update CLAUDE.md

1. Cập nhật Architecture Overview:
   - Entry point delegates
   - State management (1 config system thay vì 2)
   - Route organization (nếu tách system.py)

### Step 3: Update docs/

1. **`docs/codebase-summary.md`** - Cập nhật module listing
2. **`docs/system-architecture.md`** - Cập nhật component map
3. **`docs/code-standards.md`** - Thêm note về import conventions
4. **`docs/CHANGELOG.md`** - Thêm entry cho refactoring

### Step 4: Verify Tests

1. Run full test suite: `pytest tests/ -v`
2. Kiểm tra test files có import từ locations cũ không:
   ```bash
   grep -rn "from rag_logger import\|from rag_debugger import\|from kb_manager import\|from model_performance_tracker import\|from app_config import" tests/
   ```
3. Fix nếu có

### Step 5: Final Verification

1. Server startup: `python index_and_run.py --help`
2. Full test suite pass
3. No DeprecationWarnings trong test output (optional - shims sẽ gây warning)

## Todo List

- [ ] Update README.md project structure
- [ ] Update CLAUDE.md architecture section
- [ ] Update docs/codebase-summary.md
- [ ] Update docs/system-architecture.md
- [ ] Update docs/CHANGELOG.md
- [ ] Run `pytest tests/ -v` - verify all pass
- [ ] Commit: `docs: update documentation after project restructure`

## Success Criteria

- README phản ánh cấu trúc thực tế
- CLAUDE.md chính xác cho AI coding assistants
- Docs nhất quán với code
- All tests pass
- No broken links trong docs
