---
status: completed
approach: hybrid
risk: low
estimated_files: 35
brainstorm: plans/reports/brainstorm-260111-1037-project-restructure.md
phase1_completed: 2026-01-11
phase1_score: 10/10
phase1_review: plans/reports/code-reviewer-260111-1109-phase1-safe-cleanup.md
phase2_completed: 2026-01-11
phase2_score: 10/10
phase2_review: plans/reports/code-reviewer-260111-1406-phase2-docs-reorg.md
phase3_completed: 2026-01-11
phase3_score: 9.5/10
phase3_review: plans/reports/code-reviewer-260111-1604-phase3-scripts-folder.md
phase4_completed: 2026-01-11
phase4_score: 10/10
phase4_review: plans/reports/code-reviewer-260111-1759-phase4-empty-dirs-cleanup.md
---

# Plan: Project Restructure - Option C (Hybrid)

## Summary
Reorganize project structure by archiving backup files, moving docs to subfolders, and creating scripts folder. Keep service .py files in root to avoid import changes.

---

## Phase 1: Safe Cleanup

### 1.1 Delete Error Artifact
```bash
rm "d:/NCKH_2025/rag_vi_cpu_full/nul"
```

### 1.2 Create Archive Directory
```bash
mkdir -p "d:/NCKH_2025/rag_vi_cpu_full/_archive"
```

### 1.3 Move Backup Files to Archive
```bash
# Python backup files
mv "d:/NCKH_2025/rag_vi_cpu_full/index_and_run - Copy.py" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/index_and_run_Save.py" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"

# System prompt backups
mv "d:/NCKH_2025/rag_vi_cpu_full/system_prompt_vi - Copy.txt" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/system_prompt_vi_Save.txt" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/system_prompt_vi_enhanced.txt" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/system_prompt_vi_v2.txt" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/system_prompt_vi_v2_Cu.txt" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/system_prompt_vi_v3.txt" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/system_prompt_vi_v4.txt" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/system_prompt_vi_v5.txt" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"

# Old requirements and data files
mv "d:/NCKH_2025/rag_vi_cpu_full/requirements_Old.txt" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/canon_qa.csv" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
mv "d:/NCKH_2025/rag_vi_cpu_full/canonical_qa_seed.csv" "d:/NCKH_2025/rag_vi_cpu_full/_archive/"
```

### 1.4 Update .gitignore
Add to `.gitignore`:
```
# Archived files
_archive/
```

---

## Phase 2: Documentation Reorganization

### 2.1 Create Doc Subfolders
```bash
mkdir -p "d:/NCKH_2025/rag_vi_cpu_full/docs/guides"
mkdir -p "d:/NCKH_2025/rag_vi_cpu_full/docs/analysis"
mkdir -p "d:/NCKH_2025/rag_vi_cpu_full/docs/phases"
mkdir -p "d:/NCKH_2025/rag_vi_cpu_full/docs/reports"
mkdir -p "d:/NCKH_2025/rag_vi_cpu_full/docs/presentations"
mkdir -p "d:/NCKH_2025/rag_vi_cpu_full/docs/images"
```

### 2.2 Move to docs/guides/
```bash
mv "d:/NCKH_2025/rag_vi_cpu_full/ADVANCED_RAG_GUIDE.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/guides/"
mv "d:/NCKH_2025/rag_vi_cpu_full/HUONG_DAN_TONG_QUAN.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/guides/"
mv "d:/NCKH_2025/rag_vi_cpu_full/QUICK_START_VSCODE.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/guides/"
mv "d:/NCKH_2025/rag_vi_cpu_full/TESTING_GUIDE.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/guides/"
mv "d:/NCKH_2025/rag_vi_cpu_full/vietnamese_llm_recommendations.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/guides/"
mv "d:/NCKH_2025/rag_vi_cpu_full/VSCODE_VENV_DEBUG_GUIDE.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/guides/"
```

### 2.3 Move to docs/analysis/
```bash
mv "d:/NCKH_2025/rag_vi_cpu_full/PHAN_TICH_RAG_VARIANTS.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/analysis/"
mv "d:/NCKH_2025/rag_vi_cpu_full/PHAN_TICH_SYSTEM_PROMPT.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/analysis/"
mv "d:/NCKH_2025/rag_vi_cpu_full/PROJECT_ANALYSIS.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/analysis/"
# Rename Vietnamese filename to kebab-case
mv "d:/NCKH_2025/rag_vi_cpu_full/Đọc và phân tích codebase RAG tiếng Việt.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/analysis/codebase-analysis.md"
```

### 2.4 Move to docs/phases/
```bash
mv "d:/NCKH_2025/rag_vi_cpu_full/PHASE1_COMPLETE_SUMMARY.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/phases/"
mv "d:/NCKH_2025/rag_vi_cpu_full/PHASE1_IMPROVEMENTS.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/phases/"
mv "d:/NCKH_2025/rag_vi_cpu_full/PHASE1_REVISED_PLAN.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/phases/"
mv "d:/NCKH_2025/rag_vi_cpu_full/CITATION_VALIDATION_IMPROVEMENTS.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/phases/"
```

### 2.5 Move to docs/reports/
```bash
mv "d:/NCKH_2025/rag_vi_cpu_full/BAO_CAO_TIEN_DO_CUOC_THI.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/reports/"
mv "d:/NCKH_2025/rag_vi_cpu_full/TODO_CAI_THIEN.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/reports/"
```

### 2.6 Move to docs/presentations/
```bash
mv "d:/NCKH_2025/rag_vi_cpu_full/Báo Cáo Tiến Độ - Hệ Thống Trợ Lý AI Nội Bộ (1).pptx" "d:/NCKH_2025/rag_vi_cpu_full/docs/presentations/"
```

### 2.7 Move to docs/images/
```bash
mv "d:/NCKH_2025/rag_vi_cpu_full/TraLoiHienThi1Dong.PNG" "d:/NCKH_2025/rag_vi_cpu_full/docs/images/"
```

### 2.8 Move API_DOCS.md to docs/
```bash
mv "d:/NCKH_2025/rag_vi_cpu_full/API_DOCS.md" "d:/NCKH_2025/rag_vi_cpu_full/docs/"
```

---

## Phase 3: Scripts Folder

### 3.1 Create Scripts Directory
```bash
mkdir -p "d:/NCKH_2025/rag_vi_cpu_full/scripts"
```

### 3.2 Move Utility Scripts
```bash
mv "d:/NCKH_2025/rag_vi_cpu_full/check_and_install_packages.py" "d:/NCKH_2025/rag_vi_cpu_full/scripts/"
mv "d:/NCKH_2025/rag_vi_cpu_full/download_vietnamese_model.py" "d:/NCKH_2025/rag_vi_cpu_full/scripts/"
mv "d:/NCKH_2025/rag_vi_cpu_full/update_config.py" "d:/NCKH_2025/rag_vi_cpu_full/scripts/"
```

---

## Phase 4: Cleanup Empty Directories

### 4.1 Remove Empty api/ Directory
```bash
# Verify empty first
ls "d:/NCKH_2025/rag_vi_cpu_full/api"
# If empty, remove
rmdir "d:/NCKH_2025/rag_vi_cpu_full/api"
```

---

## Validation Checklist

- [x] `nul` file deleted
- [x] 13 backup files moved to `_archive/`
- [x] `_archive/` added to `.gitignore`
- [x] 6 docs created in `docs/guides/`
- [x] 4 docs created in `docs/analysis/`
- [x] 4 docs created in `docs/phases/`
- [x] 2 docs created in `docs/reports/`
- [x] 1 presentation moved to `docs/presentations/`
- [x] 1 image moved to `docs/images/`
- [x] 3 scripts moved to `scripts/`
- [x] Empty `api/` directory removed
- [x] Server starts: `python index_and_run.py --help`
- [x] Tests pass: `pytest tests/ -v --tb=short`

---

## Files NOT Moved (Keep in Root)

Per Option C decision, these service files stay in root:
- analytics.py
- app_config.py
- batch_processor.py
- conversation_memory.py
- deduplication.py
- enhanced_features.py
- kb_manager.py
- metadata_enhancer.py
- model_performance_tracker.py
- rag_debugger.py
- rag_logger.py
- server_integration.py
- streaming_handler.py
- streaming_llama.py
- system_prompt_vi.txt
- system_prompt_vi_v6.txt

---

## Rollback

If issues occur, restore from `_archive/` and git:
```bash
git checkout -- .
mv "_archive/*" .
```
