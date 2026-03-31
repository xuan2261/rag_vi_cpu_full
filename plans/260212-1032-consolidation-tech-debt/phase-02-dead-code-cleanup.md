# Phase 2: Dead Code Cleanup

**Priority:** HIGH | **Effort:** 1h | **Status:** pending
**Deps:** None - can parallel with Phase 1

---

## Overview

Xóa dead code đã xác nhận: 5 root deprecation shims không ai import, file `nul` (Windows artifact), và file prompt cũ. Di chuyển data files ở root vào thư mục phù hợp.

## Key Insights

- 5 root shims (`app_config.py`, `kb_manager.py`, `model_performance_tracker.py`, `rag_debugger.py`, `rag_logger.py`) - **confirmed zero callers** qua grep
- `nul` - Windows `> nul` redirect error tạo file rỗng
- `system_prompt_vi.txt` - bản cũ, đã có `system_prompt_vi_v6.txt`

---

## Task 2.1: Delete Root Deprecation Shims

### Files to Delete
```
d:\NCKH_2025\rag_vi_cpu_full\app_config.py          (8 LOC, re-exports core/app_config.py)
d:\NCKH_2025\rag_vi_cpu_full\kb_manager.py           (8 LOC, re-exports core/kb_manager.py)
d:\NCKH_2025\rag_vi_cpu_full\model_performance_tracker.py  (8 LOC, re-exports core/)
d:\NCKH_2025\rag_vi_cpu_full\rag_debugger.py         (8 LOC, re-exports core/rag_debugger.py)
d:\NCKH_2025\rag_vi_cpu_full\rag_logger.py           (8 LOC, re-exports core/rag_logger.py)
```

### Pre-delete Verification
```bash
# Confirm no imports from root-level shims
grep -rn "from app_config import" --include="*.py" .
grep -rn "from kb_manager import" --include="*.py" .
grep -rn "from model_performance_tracker import" --include="*.py" .
grep -rn "from rag_debugger import" --include="*.py" .
grep -rn "from rag_logger import" --include="*.py" .
grep -rn "import app_config" --include="*.py" .
grep -rn "import kb_manager" --include="*.py" .
grep -rn "import rag_debugger" --include="*.py" .
grep -rn "import rag_logger" --include="*.py" .
```
Nếu grep trả về kết quả (trừ chính file đó), KHÔNG xóa file đó.

---

## Task 2.2: Delete Windows Artifact

```bash
# Delete nul file (Windows redirect error artifact)
del "d:\NCKH_2025\rag_vi_cpu_full\nul"
```

---

## Task 2.3: Clean Old Prompt File

### Pre-check
```bash
# Verify system_prompt_vi.txt is NOT imported/referenced anywhere
grep -rn "system_prompt_vi.txt" --include="*.py" .
grep -rn "system_prompt_vi.txt" --include="*.html" .
```

Nếu không ai reference → archive hoặc xóa `system_prompt_vi.txt`.
Giữ `system_prompt_vi_v6.txt` (bản đang dùng).

---

## Task 2.4: Move Misplaced Root Files

| File | Current | Move to | Reason |
|------|---------|---------|--------|
| `model_performance.json` | root | `data/` | Data file |
| `performance_test_results.json` | root | `data/` | Data file |
| `rag_log_config.json` | root | `config/` | Config file |

### Pre-check
```bash
# Verify file references
grep -rn "model_performance.json" --include="*.py" .
grep -rn "performance_test_results.json" --include="*.py" .
grep -rn "rag_log_config.json" --include="*.py" .
```
Nếu có references → cập nhật paths sau khi move.

---

## Task 2.5: Update .gitignore

Thêm entries mới nếu chưa có:
```gitignore
# Windows artifacts
nul

# Data files (if not tracked)
model_performance.json
performance_test_results.json
```

---

## Verification

```bash
# 1. Confirm root is clean
ls *.py  # Should only show index_and_run.py

# 2. Run tests
pytest tests/ -v

# 3. Start server briefly to confirm no import errors
python index_and_run.py --help
```

## Todo

- [ ] Grep verify zero callers for 5 root shims
- [ ] Delete 5 root deprecation shim files
- [ ] Delete `nul` file
- [ ] Archive/delete `system_prompt_vi.txt`
- [ ] Move misplaced data/config files to correct directories
- [ ] Update file path references if needed
- [ ] Run `pytest tests/ -v` - all tests pass
- [ ] Verify `python index_and_run.py --help` works
