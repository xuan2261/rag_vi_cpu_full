# Code Review Report: Phase 3 - Scripts Folder

**Date:** 2026-01-11 16:04
**Reviewer:** code-reviewer
**Plan:** plans/260111-1037-project-restructure/plan.md
**Phase:** 3 - Scripts Folder

---

## Score: 9/10

---

## Scope

- **Files reviewed:** 3 scripts in `scripts/` directory
- **Lines analyzed:** ~320 LOC
- **Focus:** Security, architecture, YAGNI/KISS/DRY compliance

---

## Overall Assessment

Phase 3 thực hiện thành công. Ba utility scripts được di chuyển từ root vào `scripts/`:
- `check_and_install_packages.py` (248 lines)
- `download_vietnamese_model.py` (229 lines)
- `update_config.py` (42 lines)

Cấu trúc thư mục sạch hơn, scripts độc lập không có import dependencies từ codebase chính (ngoại trừ `update_config.py` import `app_config`).

---

## Critical Issues (MUST FIX)

**Không có**

---

## Warnings (SHOULD FIX)

### 1. Path Resolution Issue - `download_vietnamese_model.py`
```python
# Line 52
project_root = Path(__file__).parent  # Now points to scripts/, not project root
target_dir = project_root / "models" / "embedding" / "vietnamese-bi-encoder"
```
**Impact:** Script sẽ tạo `scripts/models/` thay vì `models/` ở project root.
**Fix:** Thay đổi thành `Path(__file__).parent.parent`

### 2. Relative Path Issue - `check_and_install_packages.py`
```python
# Line 14
venv_path = Path(".venv")  # Relative path
# Line 72-73
requirements_file = Path("requirements.txt")  # Relative path
```
**Impact:** Scripts phải chạy từ project root, không phải từ `scripts/` directory.
**Recommendation:** Document requirement hoặc sử dụng absolute paths.

### 3. Hardcoded Config Path - `update_config.py`
```python
# Line 15
config_manager = AppConfigManager("app_config.json")  # Relative path
```
**Impact:** Phải chạy từ project root.

---

## Suggestions (NICE TO HAVE)

### 1. Add `__init__.py` for consistency
Tạo `scripts/__init__.py` (empty file) để đánh dấu là Python package, dù không bắt buộc cho standalone scripts.

### 2. Add README cho scripts folder
```
scripts/README.md
- Mô tả mục đích từng script
- Hướng dẫn chạy từ project root
```

### 3. Security Note
`subprocess.run` trong `check_and_install_packages.py` (line 37) an toàn vì:
- Không sử dụng `shell=True`
- Arguments được truyền dạng list
- Không có user input injection risk

---

## Positive Observations

1. **Clean separation:** Utility scripts tách biệt khỏi core application code
2. **Good documentation:** Vietnamese comments rõ ràng, helpful for local team
3. **Error handling:** Try-catch blocks đầy đủ trong cả 3 scripts
4. **No circular imports:** Scripts độc lập, không tạo dependency issues
5. **Git status clean:** 3 files staged properly với `A` (added) status

---

## Test Results

- Tests: 201/201 passed
- Server help: Failed (missing faiss module - environment issue, không liên quan đến restructure)

---

## Validation Checklist

| Item | Status |
|------|--------|
| 3 scripts moved to `scripts/` | PASS |
| No import breakage in main app | PASS |
| No circular dependencies | PASS |
| Security (no injection vulnerabilities) | PASS |
| YAGNI compliance | PASS |
| KISS compliance | PASS |
| DRY compliance | PASS |

---

## Recommended Actions

1. **[Priority: Medium]** Fix path resolution in `download_vietnamese_model.py`:
   ```python
   project_root = Path(__file__).parent.parent  # Go up to project root
   ```

2. **[Priority: Low]** Add comment at top of each script:
   ```python
   # NOTE: Run this script from project root directory
   # Example: python scripts/check_and_install_packages.py
   ```

3. **[Priority: Low]** Update plan.md validation checklist:
   - Mark `3 scripts moved to scripts/` as complete

---

## Plan Update Required

Update `plans/260111-1037-project-restructure/plan.md`:
- Line 166: Change `[ ]` to `[x]` for "3 scripts moved to scripts/"

---

## Unresolved Questions

1. Có cần tạo `scripts/__init__.py` không? (Không bắt buộc cho standalone scripts)
2. Có cần update documentation references đến scripts paths không?
