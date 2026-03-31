# 🔍 Audit Kiến Trúc Dự Án — RAG Vi CPU Full

**Date**: 2026-03-21 | **Branch**: master | **Total**: ~21,582 LOC Python (75+ files)

---

## Tổng Quan Phát Hiện

| Loại | Số lượng | Severity |
|---|---|---|
| Dead modules (zero callers) | 4 | 🔴 High |
| Duplicate code (100% trùng) | 2 cặp | 🔴 High |
| Runtime bug ẩn | 1 | 🔴 High |
| Test-only modules trong prod | 2 | 🟠 Medium |
| Unactivated feature layer | 1 system | 🟠 Medium |
| Orphaned/misplaced files | 5 | 🟡 Low |
| Config overlap | 1 | 🟡 Low |
| Files > 400 LOC cần split | 6 | 🟡 Low |

---

## 🔴 P1 — Phải Fix (Dead Code + Bug)

### 1. `core/detection.py` → XÓA (137 LOC)

**Evidence**: `grep "from core.detection" **/*.py` = 0 matches
**Reason**: 100% trùng lặp với `utils/legal_utils.py`. Cùng 5 hàm: `guess_role_from_text`, `detect_role_from_chunk`, `detect_intents`, `detect_role_rank_from_chunk`, `normalize_legal_terms`.
**Production dùng**: `utils/legal_utils.py` (imported by `core/chunking.py`, `core/query.py`, `core/context.py`)
**Action**: Xóa file, không cần refactor.

### 2. `core/constants.py` → XÓA (146 LOC)

**Evidence**: `grep "from core.constants" **/*.py` = 0 matches
**Reason**: 100% trùng constants với `utils/legal_utils.py`. 9 constants: `RE_ARTICLE`, `RE_ANNEX`, `RE_SECTION`, `ROLE_HINTS`, `NEONODES`, `INTENT_KWS`, `TERM_NORMALIZATION`, `EXACT_ROLE_RANK_PATTERNS`, `ROLE_KEYWORDS`.
**Formerly used by**: `core/detection.py` (cũng dead).
**Action**: Xóa file.

### 3. `core/async_utils.py` → XÓA (190 LOC)

**Evidence**: `grep "from core.async_utils" **/*.py` = 0 matches
**What**: `run_in_thread`, `async_wrap`, `gather_with_limit`, `AsyncBatchProcessor`, `AsyncRetry`, `timeout_wrapper`, `cleanup_thread_pool`
**Action**: Xóa file.

### 4. BUG: `routes/api_v1.py:430` — ImportError ẩn

```python
from routes.analytics import query_history  # ← KHÔNG TỒN TẠI!
```

`routes/analytics.py` KHÔNG export `query_history`. Import nằm trong try/except nên fail silently → endpoint `/api/v1/dashboard/summary` luôn trả về `queries_today = 0`.
**Action**: Fix import hoặc xóa block dead code.

---

## 🟠 P2 — Nên Fix (Unused Features)

### 5. `core/legal_graph.py` → ARCHIVE (475 LOC)

**Evidence**: Chỉ `tests/test_legal_graph.py` import, zero production callers.
**What**: `LegalGraphRAG` — graph-based legal document traversal. Never activated.
**Action**: Move to `_archive/` hoặc ghi rõ "experimental".

### 6. `core/crag_evaluation.py` → ARCHIVE (291 LOC)

**Evidence**: Chỉ `tests/test_crag_evaluation.py` import, zero production callers.
**What**: CRAG (Corrective RAG) evaluation — prompt-based doc relevance grading + query rewrite.
**Action**: Move to `_archive/`.

### 7. `pipelines/` + `core/semantic_router.py` — UNACTIVATED LAYER (~540 LOC)

**Evidence**:
- `routes/state.py` có `set_semantic_router()` nhưng KHÔNG AI gọi nó
- 5 pipeline files (`general`, `legal`, `technical`, `comparison`, `definition`) — ~260 LOC
- `core/semantic_router.py` — 240 LOC
- Production flow: `routes/ask.py` → `pipeline_executor.py` → bypass SemanticRouter hoàn toàn

**What**: Intent-based pipeline routing qua SemanticRouter. Template selection (P5) đã wire intent→template nhưng pipeline execution chưa wire.
**Action**: Hoặc activate hoặc archive toàn bộ. Hiện tại chỉ tăng LOC.

### 8. Dead functions trong `core/model_loader.py` (183 LOC)

**Used**: Chỉ `normalize_embedding_model_path()` (by `core/model_initializer.py`)
**Dead**: `ModelCache`, `get_model_cache()`, `calculate_model_size()`, `get_model_quantization()` — zero callers
**Action**: Xóa dead functions, giữ `normalize_embedding_model_path()`.

### 9. `utils/error_messages.py` — UNUSED (142 LOC)

**Evidence**: Chỉ `utils/__init__.py` re-export. Zero production code import `get_error_message()`, `get_success_message()`.
**Why unused**: Routes dùng `core/responses.py` (ErrorCode enum) thay thế.
**Action**: Xóa file, clean `utils/__init__.py`.

---

## 🟡 P3 — Nên Cải Thiện

### 10. `core/rag_context.py` vs `routes/state.py::AppState` — DUPLICATE SINGLETON (851 LOC tổng)

| | `RAGContext` (427 LOC) | `AppState` (424 LOC) |
|---|---|---|
| Used by | `core/__init__.py` re-export, tests | **ALL routes** qua `get_app_state()` |
| Production callers | 0 | ~15 routers |

**Action**: Xóa `RAGContext` hoặc document rõ "alternative DI container, not in use". Clean `core/__init__.py` re-exports.

### 11. Orphaned Root Files

| File | Size | Status |
|---|---|---|
| `performance_test_results.json` | 446B | Zero code refs → xóa |
| `model_performance.json` | 1.7MB | Used by `model_performance_tracker.py` → gitignore hoặc move to data/ |
| `package.json` + `package-lock.json` | 30KB | Node.js dev tools → move to tools/ |
| `mermaid_diagrams/` | 516KB | Diagrams for docs → move to docs/diagrams/ |
| `debug/` | JSON session files | Runtime artifacts → gitignore |

### 12. Config Overlap: `RAGConfig` vs `AppConfigManager`

- `RAGConfig` (config_values.py): Startup config from `.env`, singleton, "nguồn sự thật duy nhất"
- `AppConfigManager` (app_config.py): Runtime persistence `app_config.json`, user preferences

**Overlap**: Cả hai hold `llm_model_path`, `embedding_model_path`.
**Action**: Document boundary rõ ràng: `RAGConfig = env defaults`, `AppConfigManager = runtime overrides`.

### 13. Files > 400 LOC

| File | LOC | Suggestion |
|---|---|---|
| `routes/ask.py` | 691 | Tách session/intent endpoints → `routes/ask_sessions.py` |
| `core/rag_debugger.py` | 677 | OK (single concern) |
| `core/kb_manager.py` | 594 | Tách indexing → `core/kb_indexer.py` |
| `routes/api_v1.py` | 529 | Tách dashboard/index/models → sub-routers |
| `routes/knowledge_base.py` | 493 | Tách upload logic |
| `index_and_run.py` | 485 | Đã delegate phần lớn → OK |

---

## Dependency Map (Production)

```
index_and_run.py
  └─ core/app_factory.py
       └─ routes/* (14 routers)
            └─ routes/state.py (AppState singleton)
                 └─ core/pipeline_executor.py
                 └─ core/model_initializer.py
                 └─ core/config_values.py (RAGConfig)
                 └─ core/search.py
                 └─ core/context.py
                 └─ utils/legal_utils.py

⚠️ UNUSED in production:
  core/detection.py, core/constants.py, core/async_utils.py
  core/legal_graph.py, core/crag_evaluation.py
  core/rag_context.py (only in core/__init__.py re-export)
  pipelines/* (5 files), core/semantic_router.py
  utils/error_messages.py
```

---

## Tổng Kết Cleanup Tiềm Năng

| Action | LOC removed | Files |
|---|---|---|
| Xóa dead modules (P1) | ~473 | 3 files |
| Archive unused features (P2) | ~766 | 2 files |
| Cleanup unused pipelines (P2) | ~540 | 6 files |
| Remove dead functions | ~120 | 2 files |
| Remove orphan files | - | 3 files |
| **Total potential** | **~1,899 LOC** | **16 files** |

→ Giảm ~9% LOC, giảm 16 files cần maintain, zero impact on production behavior.

---

## Câu Hỏi Chưa Giải Quyết

1. `legal_graph.py` + `crag_evaluation.py`: Features đang phát triển hay đã abandon?
2. `pipelines/` + `SemanticRouter`: Có kế hoạch activation không? Nếu không → archive ~540 LOC.
3. `RAGContext` vs `AppState`: Có ý định replace AppState bằng RAGContext không?
4. `node_modules/` — có cần commit lên git không? (hiện không gitignore)
