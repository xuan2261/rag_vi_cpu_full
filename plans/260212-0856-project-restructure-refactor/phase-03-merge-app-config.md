# Phase 3: Merge app_config.py Into config_values.py

**Priority:** P0 | **Effort:** Medium | **Risk:** Medium

---

## Context

- [Overview Plan](project-restructure-overview-plan.md)
- Depends on: Phase 2 completed (root files moved, imports updated)

## Overview

`app_config.py` (347 LOC) và `core/config_values.py` (166 LOC) quản lý config nhưng theo cách khác nhau. Merge thành một source of truth duy nhất.

## Key Insights

- `app_config.py` (root): `AppConfigManager` class - đọc/ghi `app_config.json`, quản lý runtime config
- `core/config_values.py`: `RAGConfig` singleton - đọc environment variables, compile-time config
- `index_and_run.py` và `core/model_initializer.py` import **CẢ HAI** → split-brain risk
- `scripts/update_config.py` chỉ dùng `app_config.py`

## Requirements

### Functional
- Một config source of truth duy nhất
- Runtime config (app_config.json) vẫn hoạt động
- Environment variable config vẫn hoạt động

### Non-functional
- Không mất config hiện tại
- Tests pass

## Architecture

**Trước:**
```
app_config.py (AppConfigManager) ← đọc app_config.json
core/config_values.py (RAGConfig) ← đọc env vars
→ 2 config systems song song, importers dùng cả 2
```

**Sau:**
```
core/config_values.py (RAGConfig) ← đọc env vars + app_config.json
app_config.py → shim re-export (deprecated)
```

## Related Code Files

### Files to MODIFY
- `core/config_values.py` - Thêm method đọc `app_config.json`
- `app_config.py` - Chuyển thành shim

### Files to UPDATE IMPORTS
- `index_and_run.py:26` - `from app_config import get_app_config`
- `core/model_initializer.py:136` - `from app_config import get_app_config` (lazy)
- `scripts/update_config.py:8` - `from app_config import AppConfigManager`

## Implementation Steps

### Step 1: Phân tích chi tiết `app_config.py`

1. Đọc full `app_config.py` để hiểu:
   - `AppConfigManager` class API
   - `get_app_config()` factory function
   - Cách nó đọc/ghi `app_config.json`
   - Các config keys nó quản lý

### Step 2: Mở rộng `RAGConfig` trong `core/config_values.py`

1. Thêm method `load_app_config(path)` vào `RAGConfig`:
   ```python
   def load_app_config(self, path: str = "app_config.json"):
       """Load runtime config from JSON file (legacy app_config support)."""
       import json
       from pathlib import Path
       config_path = Path(path)
       if config_path.exists():
           with open(config_path) as f:
               self._app_config = json.load(f)
       else:
           self._app_config = {}
   ```

2. Thêm `get_app_config()` compatibility function
3. Giữ `AppConfigManager` class trong `core/config_values.py` nếu cần thiết cho `scripts/update_config.py`

### Step 3: Tạo shim `app_config.py`

```python
"""Deprecated. Use `from core.config_values import ...` instead."""
import warnings
warnings.warn(
    "Import from 'app_config' is deprecated. Use 'from core.config_values import ...' instead.",
    DeprecationWarning, stacklevel=2
)
from core.config_values import AppConfigManager, get_app_config  # noqa: F401
```

### Step 4: Update importers

1. `index_and_run.py` → `from core.config_values import get_app_config`
2. `core/model_initializer.py` → `from core.config_values import get_app_config`
3. `scripts/update_config.py` → `from core.config_values import AppConfigManager`

### Step 5: Test

```bash
pytest tests/ -v
python index_and_run.py --help
```

## Todo List

- [ ] Đọc full `app_config.py` để hiểu API
- [ ] Merge `AppConfigManager` vào `core/config_values.py`
- [ ] Tạo shim tại root `app_config.py`
- [ ] Update 3 importers
- [ ] Run tests
- [ ] Commit: `refactor: merge app_config into core/config_values`

## Success Criteria

- Một config source of truth: `core/config_values.py`
- `app_config.json` vẫn được đọc đúng
- All tests pass
- Server khởi động bình thường

## Risk Assessment

- **Medium risk:** `AppConfigManager` có thể có logic phức tạp (read/write JSON, defaults)
- **Mitigation:** Đọc kỹ trước khi merge, giữ nguyên API surface
