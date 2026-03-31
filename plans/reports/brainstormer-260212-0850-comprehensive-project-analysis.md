# Brainstorm: Phân Tích Toàn Diện Dự Án HVHQ RAG Assistant

**Date:** 2026-02-12 | **Version:** 2.5.0 | **Branch:** master

---

## 1. Tổng Quan Dự Án

**HVHQ RAG Assistant** - Chatbot hỏi đáp RAG tiếng Việt, chạy offline trên CPU, phục vụ Học viện Hải quân Việt Nam.

**Stack:** Python 3.10-3.11 / FastAPI / FAISS / BM25 / BGE Reranker v2 / LLM GGUF (Gemma 2B/Vistral 7B)

**Số liệu tổng hợp:**

| Metric | Giá trị |
|--------|---------|
| Total Python source files | ~60+ |
| Total source LOC | ~20,000+ |
| Total test LOC | 4,286 |
| Test files | 17 |
| Files > 200 LOC | 15 |
| Files > 500 LOC | 6 |
| Root orphan files | 5 |
| Duplicate functionality pairs | 5 |
| API endpoints | ~30+ |
| Singletons | 3 |

---

## 2. Bản Đồ Cấu Trúc Hiện Tại

```
rag_vi_cpu_full/
├── index_and_run.py         (483)  # Entry point
├── kb_manager.py            (594)  # ⚠️ Root orphan
├── app_config.py            (347)  # ⚠️ Root orphan, trùng config_values
├── rag_debugger.py          (619)  # ⚠️ Root orphan
├── rag_logger.py            (315)  # ⚠️ Root orphan
├── model_performance_tracker.py (472) # ⚠️ Root orphan
│
├── core/                    (7,560 LOC - 30 files)
│   ├── __init__.py          (234)  # ⚠️ Barrel export quá lớn
│   ├── app_factory.py        (80)
│   ├── model_initializer.py (291)
│   ├── pipeline_executor.py (412)
│   ├── config_values.py     (166)  # RAGConfig singleton
│   ├── config_helpers.py     (65)
│   ├── rag_context.py       (427)  # DI container
│   ├── search.py            (267)
│   ├── cache.py             (541)  # ⚠️ >500 LOC
│   ├── context.py           (383)
│   ├── chunking.py          (265)
│   ├── conversation_memory.py (351)
│   ├── crag_evaluation.py   (291)
│   ├── detection.py         (137)
│   ├── health.py            (328)
│   ├── intent_classifier.py (274)
│   ├── kb_utils.py          (193)
│   ├── legal_graph.py       (473)
│   ├── model_loader.py      (183)
│   ├── prompt_manager.py    (238)
│   ├── qa.py                 (40)
│   ├── query.py             (323)
│   ├── response_validator.py (209)
│   ├── responses.py         (225)
│   ├── rrf_fusion.py        (221)
│   ├── semantic_router.py   (239)
│   ├── text_processing.py   (214)
│   ├── async_search.py      (154)
│   ├── async_utils.py       (190)
│   └── constants.py         (146)
│
├── routes/                  (4,293 LOC - 11 files)
│   ├── ask.py               (625)  # ⚠️ >500 LOC
│   ├── ask_streaming_handler.py (322)
│   ├── api_v1.py            (526)  # ⚠️ >500 LOC
│   ├── system.py            (724)  # ⚠️ >500 LOC - LARGEST
│   ├── knowledge_base.py    (474)
│   ├── debug.py             (455)
│   ├── models.py            (319)
│   ├── analytics.py         (315)
│   ├── state.py             (414)
│   ├── prompts.py            (93)
│   └── __init__.py           (26)
│
├── pipelines/               (277 LOC - 6 files)
│   ├── base_pipeline.py     (128)
│   ├── general_pipeline.py   (29)  # Thin wrapper
│   ├── legal_pipeline.py     (32)  # Thin wrapper
│   ├── technical_pipeline.py  (32) # Thin wrapper
│   ├── comparison_pipeline.py (32) # Thin wrapper
│   └── definition_pipeline.py (32) # Thin wrapper
│
├── adapters/langchain_adapter.py (358)
├── utils/ (712 LOC - 3 files)
├── tests/ (4,286 LOC - 17 files)
├── static/ (Frontend HTML/JS)
├── prompts/templates.yaml
├── config/intents.yaml
├── scripts/ (3 files)
├── docs/, plans/, _archive/
├── data/, index/, models/
```

---

## 3. Vấn Đề Phát Hiện

### 3.1 Files Quá Lớn (>200 LOC) — 15 files

| File | LOC | Severity |
|------|-----|----------|
| `routes/system.py` | 724 | **CRITICAL** |
| `routes/ask.py` | 625 | **CRITICAL** |
| `rag_debugger.py` | 619 | **CRITICAL** |
| `kb_manager.py` | 594 | **CRITICAL** |
| `core/cache.py` | 541 | **CRITICAL** |
| `routes/api_v1.py` | 526 | **CRITICAL** |
| `index_and_run.py` | 483 | WARNING |
| `core/legal_graph.py` | 473 | WARNING |
| `routes/knowledge_base.py` | 474 | WARNING |
| `model_performance_tracker.py` | 472 | WARNING |
| `routes/debug.py` | 455 | WARNING |
| `core/rag_context.py` | 427 | WARNING |
| `core/pipeline_executor.py` | 412 | WARNING |
| `routes/state.py` | 414 | WARNING |
| `core/context.py` | 383 | WARNING |

### 3.2 Root Orphan Files (5 files, 2,847 LOC)

Nên nằm trong `core/` package:
- `kb_manager.py` (594) → `core/knowledge/`
- `app_config.py` (347) → Xóa, merge vào `core/config_values.py`
- `rag_debugger.py` (619) → `core/debug/`
- `rag_logger.py` (315) → `core/debug/`
- `model_performance_tracker.py` (472) → `core/models/`

### 3.3 Trùng Lặp Chức Năng (5 cặp)

| Vùng trùng | File A | File B |
|------------|--------|--------|
| Config | `app_config.py` (root) | `core/config_values.py` |
| Text processing | `core/text_processing.py` | `utils/text_utils.py` |
| Legal logic | `core/legal_graph.py` | `utils/legal_utils.py` |
| Model loading | `core/model_loader.py` | `core/model_initializer.py` |
| Search | `core/search.py` | `core/async_search.py` |

### 3.4 Anti-patterns

- **`core/__init__.py` (234 LOC):** Barrel export quá lớn, circular import risk
- **3 Singletons chồng chéo:** `RAGConfig`, `RAGContext`, `AppState` - ranh giới trách nhiệm mờ
- **Pipelines quá mỏng:** 5 pipeline con ~30 LOC mỗi file, chỉ là thin wrappers

---

## 4. Đề Xuất Cải Thiện

### Phương Án A: Refactor Nhẹ (Khuyến nghị - Ít rủi ro)

```
rag_vi_cpu_full/
├── index_and_run.py              # Entry point (giữ)
├── core/
│   ├── __init__.py               # Giảm <50 LOC
│   ├── config/
│   │   ├── config_values.py      # Hấp thụ app_config.py
│   │   ├── config_helpers.py
│   │   └── constants.py
│   ├── search/
│   │   ├── hybrid_search.py      # Merge search + async_search
│   │   ├── rrf_fusion.py
│   │   └── cache.py
│   ├── context/
│   │   ├── context_builder.py
│   │   ├── chunking.py
│   │   └── text_processing.py    # Merge với text_utils
│   ├── models/
│   │   ├── model_loader.py       # Merge loader + initializer
│   │   └── model_tracker.py      # Từ root
│   ├── knowledge/
│   │   ├── kb_manager.py         # Từ root
│   │   ├── kb_utils.py
│   │   └── legal_graph.py        # Merge với legal_utils
│   ├── debug/
│   │   ├── rag_debugger.py       # Từ root
│   │   └── rag_logger.py         # Từ root
│   ├── pipeline/
│   │   ├── pipeline_executor.py
│   │   ├── base_pipeline.py
│   │   └── pipelines.py          # Consolidate 5 thin ones
│   ├── nlp/
│   │   ├── intent_classifier.py
│   │   ├── semantic_router.py
│   │   ├── detection.py
│   │   └── query.py
│   ├── memory/
│   │   └── conversation_memory.py
│   ├── validation/
│   │   ├── response_validator.py
│   │   └── crag_evaluation.py
│   ├── app_factory.py
│   ├── rag_context.py
│   ├── prompt_manager.py
│   ├── health.py
│   ├── responses.py
│   ├── async_utils.py
│   └── qa.py
├── routes/
│   ├── ask.py                    # Giảm ~400 LOC
│   ├── ask_streaming_handler.py
│   ├── api_v1/
│   │   ├── health_routes.py
│   │   ├── kb_routes.py
│   │   └── metrics_routes.py
│   ├── system.py                 # Tách nhỏ
│   ├── knowledge_base.py
│   ├── analytics.py
│   ├── debug.py
│   ├── models.py
│   ├── prompts.py
│   └── state.py
├── adapters/, static/, prompts/, config/
├── tests/, scripts/, docs/, plans/
```

### Phương Án B: Refactor Sâu (Domain-Driven)

Chia theo domain (search, knowledge, inference, api). Rủi ro cao, break nhiều import paths. Không khuyến nghị cho dự án academic.

---

## 5. Độ Ưu Tiên Hành Động

| # | Hành động | Tác động | Rủi ro | Priority |
|---|-----------|----------|--------|----------|
| 1 | Di chuyển 5 root orphan files → `core/` | Cao | Thấp | **P0** |
| 2 | Xóa `app_config.py`, dùng `config_values.py` | TB | Thấp | **P0** |
| 3 | Giảm `core/__init__.py` < 50 LOC | TB | Thấp | **P1** |
| 4 | Tách `routes/system.py` (724 LOC) | Cao | Thấp | **P1** |
| 5 | Tách `routes/ask.py` (625 LOC) | Cao | TB | **P1** |
| 6 | Merge `text_processing` + `text_utils` | Thấp | Thấp | **P2** |
| 7 | Merge `model_loader` + `model_initializer` | Thấp | TB | **P2** |
| 8 | Consolidate 5 thin pipelines | Thấp | Thấp | **P2** |
| 9 | Clarify `RAGContext` vs `AppState` boundary | Cao | Cao | **P3** |

---

## 6. Điểm Mạnh Dự Án

- **Kiến trúc RAG solid:** Hybrid search (FAISS + BM25) + Reranker là best practice
- **Offline-first:** Không phụ thuộc cloud, phù hợp môi trường quân sự
- **Test coverage tốt:** 311+ tests, 17 test files
- **Feature-rich:** Streaming, Analytics, Debug tracing, Multi-KB, Conversation memory
- **Security-aware:** XSS protection, input validation, offline libs
- **Docker ready:** Containerized deployment + Prometheus monitoring

## 7. Unresolved Questions

1. `app_config.py` vs `core/config_values.py` - có code nào chỉ dùng `app_config.py` mà không thể migrate?
2. `RAGContext` vs `AppState` - có plan nào merge 2 singleton này không?
3. Frontend files (`static/`) - có plan nào tách thành SPA framework không? Hay giữ vanilla HTML/JS?
4. Liệu 5 pipeline con có thực sự được sử dụng qua semantic router, hay chỉ general_pipeline?
