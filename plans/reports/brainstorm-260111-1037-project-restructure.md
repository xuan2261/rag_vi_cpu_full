# Brainstorm: Project Restructure & Cleanup

**Date:** 2026-01-11
**Status:** Analysis Complete
**Scope:** Rà soát và tổ chức lại thư mục project

---

## 1. Problem Statement

Project hiện tại có nhiều file backup, documentation rải rác, và cấu trúc chưa nhất quán. Cần:
- Xác định và lưu trữ các file cũ/không cần thiết
- Tổ chức lại cấu trúc thư mục hợp lý
- Đảm bảo không gây lỗi khi di chuyển

---

## 2. Current State Analysis

### 2.1 Files Identified for Archiving (Backup/Obsolete)

| File | Size | Reason |
|------|------|--------|
| `index_and_run - Copy.py` | 66KB | Backup copy of main file |
| `index_and_run_Save.py` | 170KB | Old version (3x larger than current) |
| `system_prompt_vi - Copy.txt` | 19KB | Backup of system prompt |
| `system_prompt_vi_Save.txt` | 7KB | Another backup |
| `system_prompt_vi_enhanced.txt` | 8KB | Old version |
| `system_prompt_vi_v2.txt` | 9KB | Old version |
| `system_prompt_vi_v2_Cu.txt` | 10KB | Old version (v2 backup) |
| `system_prompt_vi_v3.txt` | 11KB | Old version |
| `system_prompt_vi_v4.txt` | 18KB | Old version |
| `system_prompt_vi_v5.txt` | 12KB | Old version |
| `requirements_Old.txt` | 336B | Old requirements |
| `canon_qa.csv` | 17B | Empty (only header) |
| `canonical_qa_seed.csv` | 13KB | Seed data, may not be needed |

### 2.2 Files to DELETE (Not Archive)

| File | Reason |
|------|--------|
| `nul` | Windows error artifact (created by mistake) |

### 2.3 Documentation in Root (Should Move to docs/)

| File | Size | Suggested Location |
|------|------|-------------------|
| `ADVANCED_RAG_GUIDE.md` | 8KB | `docs/guides/` |
| `API_DOCS.md` | 7KB | `docs/` (merge with API_REFERENCE.md?) |
| `BAO_CAO_TIEN_DO_CUOC_THI.md` | 11KB | `docs/reports/` |
| `CITATION_VALIDATION_IMPROVEMENTS.md` | 14KB | `docs/improvements/` |
| `HUONG_DAN_TONG_QUAN.md` | 46KB | `docs/guides/` |
| `PHAN_TICH_RAG_VARIANTS.md` | 15KB | `docs/analysis/` |
| `PHAN_TICH_SYSTEM_PROMPT.md` | 10KB | `docs/analysis/` |
| `PHASE1_COMPLETE_SUMMARY.md` | 7KB | `docs/phases/` |
| `PHASE1_IMPROVEMENTS.md` | 13KB | `docs/phases/` |
| `PHASE1_REVISED_PLAN.md` | 11KB | `docs/phases/` |
| `PROJECT_ANALYSIS.md` | 12KB | `docs/analysis/` |
| `QUICK_START_VSCODE.md` | 6KB | `docs/guides/` |
| `TESTING_GUIDE.md` | 7KB | `docs/guides/` |
| `TODO_CAI_THIEN.md` | 15KB | `docs/` or DELETE if outdated |
| `vietnamese_llm_recommendations.md` | 8KB | `docs/guides/` |
| `VSCODE_VENV_DEBUG_GUIDE.md` | 11KB | `docs/guides/` |
| `Đọc và phân tích codebase RAG tiếng Việt.md` | 232KB | `docs/analysis/` |

### 2.4 Non-Code Files in Root

| File | Size | Suggested Action |
|------|------|------------------|
| `Báo Cáo Tiến Độ...pptx` | 3MB | Move to `docs/presentations/` |
| `TraLoiHienThi1Dong.PNG` | 61KB | Move to `docs/images/` or `static/images/` |
| `model_performance.json` | 1.2MB | Keep (runtime data) |
| `performance_test_results.json` | 446B | Keep or move to `data/` |

### 2.5 Empty/Minimal Directories

| Directory | Status |
|-----------|--------|
| `api/` | Empty - consider removing |
| `tools/` | Only 2 stub files - review necessity |

### 2.6 Root-Level Python Files (Active, Keep in Place)

These are actively imported by `index_and_run.py`:
- `analytics.py` - Used via `enhanced_features.py`
- `app_config.py` - Config management
- `batch_processor.py` - Document batch processing
- `conversation_memory.py` - Conversation state
- `deduplication.py` - Document deduplication
- `enhanced_features.py` - Feature integration
- `kb_manager.py` - Knowledge base management
- `metadata_enhancer.py` - Metadata processing
- `model_performance_tracker.py` - Model metrics
- `rag_debugger.py` - Debug tracing
- `rag_logger.py` - Logging
- `server_integration.py` - Server integration
- `streaming_handler.py` - Streaming responses
- `streaming_llama.py` - LLama streaming

**Utility scripts (optional move to `scripts/`):**
- `check_and_install_packages.py`
- `download_vietnamese_model.py`
- `update_config.py`

---

## 3. Proposed Structure

```
rag_vi_cpu_full/
├── index_and_run.py          # Main entry point
├── README.md                  # Project overview
├── CLAUDE.md                  # Claude Code instructions
├── requirements.in
├── .env
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── app_config.json
├── app_config.py
├── rag_log_config.json
├── system_prompt_vi.txt       # Active prompt (v6 renamed)
│
├── core/                      # Core modules (existing)
├── routes/                    # FastAPI routes (existing)
├── utils/                     # Utilities (existing)
├── static/                    # Frontend (existing)
├── tests/                     # Tests (existing)
├── models/                    # ML models (existing)
├── index/                     # FAISS indexes (existing)
├── data/                      # Knowledge bases (existing)
├── debug/                     # Debug sessions (existing)
├── conversation_history/      # Chat history (existing)
├── docker/                    # Docker configs (existing)
│
├── services/                  # NEW: Move root .py files here
│   ├── __init__.py
│   ├── analytics.py
│   ├── batch_processor.py
│   ├── conversation_memory.py
│   ├── deduplication.py
│   ├── enhanced_features.py
│   ├── kb_manager.py
│   ├── metadata_enhancer.py
│   ├── model_performance_tracker.py
│   ├── rag_debugger.py
│   ├── rag_logger.py
│   ├── server_integration.py
│   ├── streaming_handler.py
│   └── streaming_llama.py
│
├── scripts/                   # NEW: Setup/utility scripts
│   ├── check_and_install_packages.py
│   ├── download_vietnamese_model.py
│   └── update_config.py
│
├── docs/                      # REORGANIZED
│   ├── API_REFERENCE.md
│   ├── ARCHITECTURE.md
│   ├── CHANGELOG.md
│   ├── DASHBOARDS.md
│   ├── DEVELOPER_GUIDE.md
│   ├── INSTALLATION.md
│   ├── MODULES.md
│   ├── UPGRADE_RECOMMENDATIONS.md
│   ├── USER_GUIDE.md
│   ├── guides/                # NEW subfolder
│   │   ├── ADVANCED_RAG_GUIDE.md
│   │   ├── HUONG_DAN_TONG_QUAN.md
│   │   ├── QUICK_START_VSCODE.md
│   │   ├── TESTING_GUIDE.md
│   │   ├── vietnamese_llm_recommendations.md
│   │   └── VSCODE_VENV_DEBUG_GUIDE.md
│   ├── analysis/              # NEW subfolder
│   │   ├── PHAN_TICH_RAG_VARIANTS.md
│   │   ├── PHAN_TICH_SYSTEM_PROMPT.md
│   │   ├── PROJECT_ANALYSIS.md
│   │   └── codebase-analysis.md
│   ├── phases/                # NEW subfolder
│   │   ├── PHASE1_COMPLETE_SUMMARY.md
│   │   ├── PHASE1_IMPROVEMENTS.md
│   │   ├── PHASE1_REVISED_PLAN.md
│   │   └── CITATION_VALIDATION_IMPROVEMENTS.md
│   ├── reports/               # NEW subfolder
│   │   └── BAO_CAO_TIEN_DO_CUOC_THI.md
│   ├── presentations/         # NEW subfolder
│   │   └── Báo Cáo Tiến Độ...pptx
│   └── images/                # NEW subfolder
│       └── TraLoiHienThi1Dong.PNG
│
├── _archive/                  # NEW: Archived files
│   ├── index_and_run - Copy.py
│   ├── index_and_run_Save.py
│   ├── system_prompt_vi - Copy.txt
│   ├── system_prompt_vi_Save.txt
│   ├── system_prompt_vi_enhanced.txt
│   ├── system_prompt_vi_v2.txt
│   ├── system_prompt_vi_v2_Cu.txt
│   ├── system_prompt_vi_v3.txt
│   ├── system_prompt_vi_v4.txt
│   ├── system_prompt_vi_v5.txt
│   ├── requirements_Old.txt
│   ├── canon_qa.csv
│   └── canonical_qa_seed.csv
│
└── plans/                     # Plans (existing)
```

---

## 4. Approach Options

### Option A: Full Restructure (Recommended)
- Move all root `.py` files to `services/`
- Update all imports across codebase
- Move docs to subfolders
- Archive old files

**Pros:** Clean structure, professional, scalable
**Cons:** Requires import updates, higher risk of breaking

### Option B: Minimal Cleanup (Safe)
- Only archive backup files
- Move docs to `docs/` subfolders
- Keep Python files in root
- Delete `nul` file

**Pros:** Low risk, quick to implement
**Cons:** Root still cluttered with 14+ .py files

### Option C: Hybrid (Balanced)
- Archive backup files
- Move docs to subfolders
- Move only utility scripts to `scripts/`
- Keep service .py files in root (avoid import changes)

**Pros:** Moderate cleanup, minimal breaking changes
**Cons:** Root still has many files

---

## 5. Implementation Risk Assessment

### High Risk Actions
| Action | Risk | Mitigation |
|--------|------|------------|
| Moving .py files | Import breaks | Update all imports, run tests |
| Renaming files | Reference breaks | Search and replace all refs |

### Low Risk Actions
| Action | Risk | Mitigation |
|--------|------|------------|
| Moving .md files | None | No code references |
| Archiving backups | None | Files are unused |
| Deleting `nul` | None | Error artifact |

---

## 6. Recommended Execution Order

1. **Phase 1: Safe Cleanup** (No risk)
   - Delete `nul` file
   - Move backup files to `_archive/`
   - Add `_archive/` to `.gitignore`

2. **Phase 2: Documentation** (No risk)
   - Create `docs/` subfolders
   - Move markdown files
   - Move presentations/images

3. **Phase 3: Scripts** (Low risk)
   - Create `scripts/` folder
   - Move utility scripts
   - Update any shell scripts that call them

4. **Phase 4: Services** (Medium risk - Optional)
   - Create `services/` folder
   - Move service .py files
   - Update all imports
   - Run full test suite

---

## 7. Files Summary

| Category | Count | Total Size |
|----------|-------|------------|
| To Archive | 13 files | ~330KB |
| To Delete | 1 file | 92B |
| Docs to Move | 17 files | ~450KB |
| Scripts to Move | 3 files | ~19KB |
| Services (optional) | 14 files | ~200KB |

---

## 8. Success Criteria

- [ ] No backup/copy files in root
- [ ] All documentation in `docs/`
- [ ] `_archive/` added to `.gitignore`
- [ ] All tests pass after restructure
- [ ] Imports work correctly
- [ ] Server starts without errors

---

## 9. Unresolved Questions

1. **API_DOCS.md vs docs/API_REFERENCE.md**: Có nên merge 2 file này không?
2. **TODO_CAI_THIEN.md**: File này còn relevant không hay nên delete?
3. **canonical_qa_seed.csv**: File này có được sử dụng không?
4. **tools/ directory**: Có plan sử dụng OCR/PDF processing không?
5. **Chọn Option nào**: A (Full), B (Minimal), hay C (Hybrid)?

---

## 10. Next Steps

Sau khi brainstorm được approve, có thể tạo implementation plan với `/plan:fast` hoặc `/plan:hard`.
