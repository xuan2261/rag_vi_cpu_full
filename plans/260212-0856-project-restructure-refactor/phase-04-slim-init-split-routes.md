# Phase 4: Slim core/__init__.py & Split Large Route Files

**Priority:** P1 | **Effort:** Medium | **Risk:** Low

---

## Context

- [Overview Plan](project-restructure-overview-plan.md)
- Depends on: Phase 3 completed

## Overview

1. Giảm `core/__init__.py` từ 234 LOC xuống <50 LOC
2. Tách `routes/system.py` (724 LOC) - file lớn nhất

## Part A: Slim `core/__init__.py`

### Current State (234 LOC)
Re-export ~50+ symbols từ 15+ sub-modules. Tạo tight coupling, circular import risk.

### Target State (<50 LOC)
Chỉ giữ exports thiết yếu nhất. Callers import trực tiếp từ sub-modules.

### Implementation Steps

1. **Tìm tất cả `from core import X` patterns** trong codebase
   ```bash
   grep -rn "from core import" --include="*.py"
   ```

2. **Phân loại exports theo tần suất sử dụng:**
   - **Keep:** `get_config`, `get_rag_context`, `RAGConfig`, `RAGContext` (core API)
   - **Remove:** Tất cả re-exports ít dùng (callers đổi sang import trực tiếp)

3. **Update callers** từ `from core import X` → `from core.specific_module import X`
   - Ví dụ: `from core import legal_chunk` → `from core.chunking import legal_chunk`

4. **Giảm `core/__init__.py`:**
   ```python
   """Core package for RAG Vietnamese System."""
   from .config_values import RAGConfig, get_config
   from .rag_context import RAGContext, get_rag_context

   __all__ = ["RAGConfig", "get_config", "RAGContext", "get_rag_context"]
   ```

5. **Run tests** → fix broken imports

## Part B: Split `routes/system.py` (724 LOC)

### Current State
File lớn nhất, chứa nhiều endpoint groups lẫn lộn.

### Implementation Steps

1. **Đọc `routes/system.py`** để xác định logical groups
2. **Tách theo endpoint groups** (ước tính):
   - `routes/system.py` - Giữ system info endpoints (~200 LOC)
   - `routes/system_config.py` - Config management endpoints (nếu có)
   - `routes/system_logging.py` - Logging endpoints (nếu có)
3. **Update `core/app_factory.py`** để import các router mới
4. **Run tests**

### Lưu ý
- Cần đọc file thực tế để xác định cách tách tối ưu
- Mỗi router file mới nên <200 LOC
- Giữ nguyên URL paths (không break API)

## Todo List

- [ ] Grep tất cả `from core import` patterns
- [ ] Phân loại và giảm exports trong `core/__init__.py`
- [ ] Update callers sang direct imports
- [ ] Đọc và phân tích `routes/system.py`
- [ ] Tách `routes/system.py` theo logical groups
- [ ] Update `core/app_factory.py` router registration
- [ ] Run full test suite
- [ ] Commit: `refactor: slim core/__init__.py and split routes/system.py`

## Success Criteria

- `core/__init__.py` < 50 LOC
- `routes/system.py` < 300 LOC
- Mỗi file mới < 200 LOC
- All tests pass
- API endpoints không thay đổi

## Risk Assessment

- **Low risk:** Chỉ thay đổi import paths, không thay đổi logic
- **Concern:** Nhiều callers cần update (grep trước để đánh giá scope)
