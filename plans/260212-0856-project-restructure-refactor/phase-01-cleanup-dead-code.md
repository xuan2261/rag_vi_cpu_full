# Phase 1: Cleanup Dead Code & Archive Unused Files

**Priority:** P0 | **Effort:** Low | **Risk:** Very Low

---

## Context

- [Brainstorm Report](../reports/brainstormer-260212-0850-comprehensive-project-analysis.md)
- [Overview Plan](project-restructure-overview-plan.md)

## Overview

Xóa/archive dead code đã xác nhận qua dependency analysis. Không có production code nào import các file này.

## Key Insights

- `utils/text_utils.py` có **0 importers** - hoàn toàn dead
- 4 pipeline con (legal, technical, comparison, definition) được import qua `pipelines/__init__.py` → `semantic_router.py` nhưng **không bao giờ được gọi** trong production flow. Tuy nhiên, chúng được register trong `SemanticRouter._register_default_pipelines()` nên **giữ lại** để semantic router có thể route tới khi cần
- `core/legal_graph.py` chỉ có test import - gần dead nhưng giữ lại vì test coverage

## Requirements

### Functional
- Xóa files dead code đã xác nhận
- Archive (không xóa) files gần-dead để tham khảo sau

### Non-functional
- Không break bất kỳ import nào
- Tất cả 311+ tests vẫn pass

## Related Code Files

### Files to DELETE (move to `_archive/`)
- `utils/text_utils.py` (221 LOC) - 0 importers, confirmed dead

### Files to KEEP (ngược lại với brainstorm ban đầu)
- 4 pipeline con - đang được register trong `SemanticRouter`
- `core/legal_graph.py` - có test coverage
- `utils/legal_utils.py` - 4 importers trong production code

## Implementation Steps

1. **Move `utils/text_utils.py` → `_archive/text_utils.py`**
   ```bash
   mv utils/text_utils.py _archive/text_utils.py
   ```

2. **Kiểm tra `utils/__init__.py`** - xóa bất kỳ import nào từ `text_utils`

3. **Kiểm tra `utils/` directory** - nếu chỉ còn `error_messages.py` và `legal_utils.py`, giữ nguyên

4. **Run tests**
   ```bash
   pytest tests/ -v
   ```

## Todo List

- [ ] Move `utils/text_utils.py` → `_archive/`
- [ ] Clean `utils/__init__.py` nếu cần
- [ ] Run `pytest tests/ -v` - verify all pass
- [ ] Commit: `refactor: archive dead code utils/text_utils.py`

## Success Criteria

- All 311+ tests pass
- No import errors
- `utils/text_utils.py` không còn trong source tree

## Risk Assessment

- **Risk:** Very Low - file có 0 importers, archive (không xóa) nên có thể revert dễ dàng
