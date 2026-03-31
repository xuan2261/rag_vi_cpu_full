---
status: pending
created: 2026-02-12
branch: master
type: refactor
priority: high
estimated_phases: 5
---

# Plan: Project Restructure & Refactor

**Mục tiêu:** Tái cấu trúc dự án HVHQ RAG Assistant v2.5.0, giải quyết 6 vấn đề chính phát hiện trong brainstorm analysis.

**Báo cáo phân tích gốc:** [brainstormer-260212-0850-comprehensive-project-analysis.md](../reports/brainstormer-260212-0850-comprehensive-project-analysis.md)

---

## Tóm Tắt Vấn Đề

| # | Vấn đề | Tác động |
|---|--------|----------|
| 1 | 5 root orphan files (2,847 LOC) | Import paths không chuẩn |
| 2 | `app_config.py` trùng `config_values.py` | Config split-brain |
| 3 | Dead code: `utils/text_utils.py`, 4 pipelines unused in production | Bloat codebase |
| 4 | `core/__init__.py` barrel export (234 LOC) | Circular import risk |
| 5 | 6 files >500 LOC | Khó maintain |
| 6 | 3 Singletons chồng chéo | Ranh giới mờ |

---

## Dependency Analysis (từ scout)

### Root Orphan Import Map

| Root File | Importers | Ghi chú |
|-----------|-----------|---------|
| `kb_manager.py` | index_and_run.py | 1 importer |
| `app_config.py` | index_and_run.py, core/model_initializer.py, scripts/update_config.py | 3 importers |
| `rag_debugger.py` | index_and_run.py, core/pipeline_executor.py | 2 importers |
| `rag_logger.py` | index_and_run.py, kb_manager.py, app_config.py, core/app_factory.py, core/pipeline_executor.py, core/model_initializer.py | **6 importers** - nhiều nhất |
| `model_performance_tracker.py` | index_and_run.py, core/model_initializer.py, routes/ask.py | 3 importers |

### Dead Code Confirmed

| File | Status | Evidence |
|------|--------|----------|
| `utils/text_utils.py` (221 LOC) | **DEAD** | 0 importers |
| `pipelines/legal_pipeline.py` | **DEAD** | Chỉ re-export qua `__init__.py`, ko ai gọi |
| `pipelines/technical_pipeline.py` | **DEAD** | Chỉ re-export qua `__init__.py`, ko ai gọi |
| `pipelines/comparison_pipeline.py` | **DEAD** | Chỉ re-export qua `__init__.py`, ko ai gọi |
| `pipelines/definition_pipeline.py` | **DEAD** | Chỉ re-export qua `__init__.py`, ko ai gọi |

**Lưu ý:** 4 pipeline "dead" ĐANG được import qua `semantic_router.py:49` → `pipelines/__init__.py`. Nhưng `SemanticRouter` chỉ gọi `general_pipeline` thực tế. Giữ lại nhưng consolidate.

### NOT Duplicate (xác nhận)

| Cặp | Kết luận |
|-----|----------|
| `core/model_loader.py` vs `core/model_initializer.py` | Quan hệ dependency (loader→initializer), KHÔNG trùng |
| `core/search.py` vs `core/async_search.py` | Quan hệ bổ sung (async wrapper), KHÔNG trùng |
| `core/legal_graph.py` vs `utils/legal_utils.py` | Khác mục đích (graph RAG vs helpers), KHÔNG trùng |

---

## Phases Overview

| Phase | Mô tả | Priority | Effort | Risk | Status |
|-------|--------|----------|--------|------|--------|
| [Phase 1](phase-01-cleanup-dead-code.md) | Xóa dead code & archive unused files | P0 | Low | Very Low | ⬜ |
| [Phase 2](phase-02-move-root-orphans.md) | Di chuyển 5 root orphan files vào `core/` | P0 | Medium | Low | ⬜ |
| [Phase 3](phase-03-merge-app-config.md) | Merge `app_config.py` vào `config_values.py` | P0 | Medium | Medium | ⬜ |
| [Phase 4](phase-04-slim-init-split-routes.md) | Giảm `core/__init__.py` & tách routes lớn | P1 | Medium | Low | ⬜ |
| [Phase 5](phase-05-update-tests-documentation-readme.md) | Cập nhật tests, docs, README | P1 | Low | Very Low | ⬜ |

**Dependency chain:** Phase 1 → Phase 2 → Phase 3 → Phase 4 → Phase 5

---

## Nguyên Tắc Refactor

1. **Backwards-compatible imports:** Giữ re-export tại vị trí cũ (deprecated) trong giai đoạn chuyển tiếp
2. **Test-first verification:** Chạy `pytest tests/ -v` sau mỗi phase
3. **Atomic commits:** Mỗi phase = 1 commit rõ ràng
4. **No feature changes:** Chỉ refactor, không thêm/bớt tính năng
5. **Import compatibility shims:** Tại file gốc (root), thêm re-export + DeprecationWarning
