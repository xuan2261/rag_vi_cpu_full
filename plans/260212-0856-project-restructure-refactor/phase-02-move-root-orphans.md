# Phase 2: Move Root Orphan Files Into core/ Package

**Priority:** P0 | **Effort:** Medium | **Risk:** Low

---

## Context

- [Overview Plan](project-restructure-overview-plan.md)
- Depends on: Phase 1 completed

## Overview

Di chuyển 5 root-level Python files vào `core/` package với backwards-compatible import shims tại vị trí cũ.

## Key Insights (từ dependency analysis)

| Root File | LOC | Importers | Target Location |
|-----------|-----|-----------|-----------------|
| `rag_logger.py` | 315 | **6 files** | `core/rag_logger.py` |
| `rag_debugger.py` | 619 | 2 files | `core/rag_debugger.py` |
| `kb_manager.py` | 594 | 1 file | `core/kb_manager.py` |
| `model_performance_tracker.py` | 472 | 3 files | `core/model_performance_tracker.py` |
| `app_config.py` | 347 | 3 files | **Phase 3 xử lý riêng** (merge vào config_values) |

**Lưu ý:** `app_config.py` KHÔNG di chuyển ở phase này. Phase 3 sẽ merge nó.

## Requirements

### Functional
- 4 files di chuyển vào `core/` (không tạo sub-packages mới, giữ flat)
- Import shim tại root: re-export + DeprecationWarning
- Tất cả existing imports tiếp tục hoạt động

### Non-functional
- Zero downtime - không break runtime
- Tests vẫn pass 100%

## Implementation Steps

### Step 1: Di chuyển `rag_logger.py` (6 importers - nhiều nhất, làm trước)

1. **Copy** `rag_logger.py` → `core/rag_logger.py`
2. **Tạo shim** tại root `rag_logger.py`:
   ```python
   """Backwards-compatible import shim. Use `from core.rag_logger import ...` instead."""
   import warnings
   warnings.warn(
       "Import from 'rag_logger' is deprecated. Use 'from core.rag_logger import ...' instead.",
       DeprecationWarning, stacklevel=2
   )
   from core.rag_logger import *  # noqa: F401,F403
   from core.rag_logger import rag_logger  # explicit re-export
   ```
3. **Update importers** (6 files):
   - `index_and_run.py:61` → `from core.rag_logger import rag_logger`
   - `kb_manager.py:28` → `from core.rag_logger import rag_logger`
   - `app_config.py:25` → `from core.rag_logger import rag_logger`
   - `core/app_factory.py:12` → `from core.rag_logger import rag_logger`
   - `core/pipeline_executor.py:30` → `from core.rag_logger import rag_logger`
   - `core/model_initializer.py:12` → `from core.rag_logger import rag_logger`
4. **Run tests** → verify pass

### Step 2: Di chuyển `rag_debugger.py` (2 importers)

1. **Copy** `rag_debugger.py` → `core/rag_debugger.py`
2. **Tạo shim** tại root `rag_debugger.py` (same pattern as Step 1)
3. **Update importers** (2 files):
   - `index_and_run.py:60` → `from core.rag_debugger import rag_debugger`
   - `core/pipeline_executor.py:29` → `from core.rag_debugger import rag_debugger`
4. **Run tests** → verify pass

### Step 3: Di chuyển `model_performance_tracker.py` (3 importers)

1. **Copy** → `core/model_performance_tracker.py`
2. **Tạo shim** tại root
3. **Update importers** (3 files):
   - `index_and_run.py:59` → `from core.model_performance_tracker import ModelInfo, model_tracker`
   - `core/model_initializer.py:11` → `from core.model_performance_tracker import ModelInfo, model_tracker`
   - `routes/ask.py:18` → `from core.model_performance_tracker import ModelInfo`
4. **Run tests** → verify pass

### Step 4: Di chuyển `kb_manager.py` (1 importer)

1. **Copy** → `core/kb_manager.py`
2. **Cập nhật import** bên trong `core/kb_manager.py`:
   - `from rag_logger import rag_logger` → `from core.rag_logger import rag_logger` (đã move ở Step 1)
3. **Tạo shim** tại root
4. **Update importer** (1 file):
   - `index_and_run.py:58` → `from core.kb_manager import get_kb_manager`
5. **Run tests** → verify pass

### Step 5: Cleanup

1. Verify tất cả root shim files chạy đúng (import test)
2. Run full test suite: `pytest tests/ -v`
3. Kiểm tra server start: `python index_and_run.py --help`

## Todo List

- [ ] Move `rag_logger.py` → `core/` + shim + update 6 importers
- [ ] Move `rag_debugger.py` → `core/` + shim + update 2 importers
- [ ] Move `model_performance_tracker.py` → `core/` + shim + update 3 importers
- [ ] Move `kb_manager.py` → `core/` + shim + update 1 importer
- [ ] Run full test suite
- [ ] Verify server startup
- [ ] Commit: `refactor: move root orphan files into core/ package`

## Success Criteria

- 4 files nằm trong `core/`
- Root shim files re-export đúng (backwards compatible)
- All 311+ tests pass
- Server khởi động bình thường

## Risk Assessment

- **Low risk:** Shim pattern đảm bảo backwards compatibility
- **Mitigation:** Nếu circular import xảy ra ở `core/rag_logger.py` (vì nó import từ root trước khi move), fix bằng cách loại bỏ dependency ngược
