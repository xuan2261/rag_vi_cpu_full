# Phân Tích Toàn Diện Dự Án RAG Vietnamese CPU

**Date:** 2026-02-12 | **Version:** 2.5.0 | **Type:** Comprehensive Analysis

---

## 1. Tổng Quan Dự Án

**Mục đích:** Hệ thống RAG (Retrieval-Augmented Generation) tiếng Việt cho Học viện Hải quân, chạy offline trên CPU.

| Metric | Giá trị |
|--------|---------|
| Tổng LOC Python | ~25,400 |
| Tổng file .py | ~88 |
| Unit Tests | ~311+ (17 test files) |
| API Endpoints | 66 |
| Frontend LOC | ~10,300 |
| Phiên bản | 2.5.0 |

---

## 2. Bố Trí Thư Mục Hiện Tại

```
rag_vi_cpu_full/
├── index_and_run.py          ⚠️ 1634 LOC - ENTRY POINT (quá lớn)
├── app_config.py             ✅ 347 LOC - UI settings, model paths (ĐANG DÙNG)
├── kb_manager.py             ✅ 594 LOC - KB manager (ĐANG DÙNG)
├── rag_debugger.py           ✅ 619 LOC - Debug tracing (ĐANG DÙNG)
├── rag_logger.py             ✅ 315 LOC - Logging (ĐANG DÙNG)
├── model_performance_tracker.py ✅ 472 LOC - (ĐANG DÙNG bởi index_and_run + routes/ask)
│
├── analytics.py              ❓ 463 LOC - KHÔNG IMPORT bởi ai
├── batch_processor.py        ❓ 404 LOC - KHÔNG IMPORT bởi ai
├── conversation_memory.py    ❓ 486 LOC - KHÔNG IMPORT (trùng core/)
├── deduplication.py          ❓ 414 LOC - KHÔNG IMPORT bởi ai
├── enhanced_features.py      ❓ 530 LOC - KHÔNG IMPORT bởi ai
├── metadata_enhancer.py      ❓ 387 LOC - KHÔNG IMPORT bởi ai
├── server_integration.py     ❓ 407 LOC - KHÔNG IMPORT bởi ai
├── streaming_handler.py      ❓ 261 LOC - KHÔNG IMPORT bởi ai
├── streaming_llama.py        ❓ 233 LOC - TỰ IMPORT CHÍNH NÓ (lỗi)
│
├── core/                     ✅ 27 modules, ~6,777 LOC - LÕI HỆ THỐNG
├── routes/                   ✅ 10 modules, ~4,685 LOC - API ROUTES
├── tests/                    ✅ 17 files, ~4,286 LOC
├── utils/                    ✅ 4 files, 712 LOC
├── adapters/                 ✅ 2 files, 393 LOC
├── pipelines/                ✅ 7 files, 309 LOC
├── prompts/                  ✅ Templates YAML
├── config/                   ✅ intents.yaml
├── scripts/                  ✅ Utility scripts
├── static/                   ✅ Frontend HTML/JS
├── models/                   ✅ AI models (LLM, Embedding, Reranker)
├── data/                     ✅ Knowledge base documents
├── index/                    ✅ FAISS & BM25 indices
├── docs/                     ✅ Documentation
├── _archive/                 ⚠️ Legacy files (170KB backup)
├── tools/                    ❌ Stubs only (1 line)
├── debug/                    ❌ Empty directory
│
├── nul                       ❌ File rỗng - lỗi Windows
├── " - Copy.env"             ❌ Bản sao .env
├── .coverage                 ❌ Nên gitignore
├── prompts/templates.yaml.backup  ❌ Backup file
└── node_modules/             ❌ Nên gitignore
```

---

## 3. Phân Tích Import Graph (Root-level files)

### ĐANG ĐƯỢC SỬ DỤNG (5 files)
| File | Import bởi | Vai trò |
|------|-----------|---------|
| `app_config.py` | `index_and_run.py`, `scripts/update_config.py` | UI config persistence |
| `kb_manager.py` | `index_and_run.py` | Knowledge base manager |
| `rag_debugger.py` | `index_and_run.py` | Debug tracing |
| `rag_logger.py` | `index_and_run.py`, `app_config.py`, `kb_manager.py` | Logging |
| `model_performance_tracker.py` | `index_and_run.py`, `routes/ask.py` | Model metrics |

### KHÔNG IMPORT = DEAD CODE TIỀM NĂNG (8 files, ~3,582 LOC)
| File | LOC | Lý do nghi ngờ |
|------|-----|----------------|
| `analytics.py` | 463 | Trùng tên với `routes/analytics.py`, không ai import |
| `batch_processor.py` | 404 | Không ai import |
| `conversation_memory.py` | 486 | Trùng `core/conversation_memory.py`, không ai import |
| `deduplication.py` | 414 | Không ai import |
| `enhanced_features.py` | 530 | Tên chung chung, không ai import |
| `metadata_enhancer.py` | 387 | Không ai import |
| `server_integration.py` | 407 | Không ai import |
| `streaming_handler.py` | 261 | Không ai import |
| `streaming_llama.py` | 233 | Tự import chính nó (lỗi circular) |

**Tổng dead code ước tính: ~3,582 LOC (14% codebase)**

---

## 4. Files Cần Xử Lý Khẩn Cấp

### 4.1 Files QUÁ LỚN (>200 LOC guideline)

| File | LOC | Gấp X lần | Hành động đề xuất |
|------|-----|-----------|-------------------|
| `index_and_run.py` | 1634 | 8.2x | Tách: startup, pipeline, model_init, route_registration |
| `routes/ask.py` | 1339 | 6.7x | Tách: RAG pipeline logic ra module riêng |
| `routes/system.py` | 724 | 3.6x | Tách thành sub-modules |
| `rag_debugger.py` | 619 | 3.1x | Tách: session_mgmt vs tracing |
| `kb_manager.py` | 594 | 3.0x | Tách: CRUD vs indexing |
| `core/cache.py` | 541 | 2.7x | Tách: mỗi layer riêng file |
| `enhanced_features.py` | 530 | 2.6x | Dead code - xóa |
| `routes/api_v1.py` | 526 | 2.6x | Tách health/metrics vs KB endpoints |

### 4.2 Files Rác (nên xóa/gitignore)

| File | Hành động |
|------|-----------|
| `nul` | Xóa (lỗi Windows) |
| `" - Copy.env"` | Xóa (bản sao .env) |
| `.coverage` | Thêm vào .gitignore |
| `prompts/templates.yaml.backup` | Xóa hoặc gitignore |
| `node_modules/` | Thêm vào .gitignore |
| `_archive/index_and_run_Save.py` (170KB) | Xóa khỏi tracking |
| `tools/pdf_to_txt.py` (1 dòng stub) | Xóa |
| `tools/ocr_stub.txt` | Xóa |
| `debug/` (thư mục rỗng) | Xóa |

---

## 5. Kiến Trúc Hiện Tại - Đánh Giá

### 5.1 Điểm Mạnh

| Khía cạnh | Chi tiết |
|-----------|----------|
| **Singleton Pattern** | 10 singletons quản lý state rõ ràng |
| **DI Container** | RAGContext → AppState bridge tốt |
| **Hybrid Search** | FAISS + BM25 parallel, reranker, RRF fusion |
| **Multi-tier Cache** | 4 layer cache (Exact, Semantic, Embedding, Rerank) |
| **Test Coverage** | 311+ tests, ~88% coverage |
| **API Design** | 66 endpoints, standard response format, versioning |
| **Offline-first** | Không phụ thuộc CDN, internet |
| **Pipeline Strategy** | 5 pipelines cho từng intent |
| **Documentation** | 8 docs files, comprehensive |

### 5.2 Điểm Yếu

| Vấn đề | Mức độ | Chi tiết |
|--------|--------|----------|
| **God file** | 🔴 Critical | `index_and_run.py` 1634 LOC làm quá nhiều việc |
| **Fat router** | 🔴 Critical | `routes/ask.py` 1339 LOC chứa business logic |
| **Dead code** | 🟡 High | ~3,582 LOC (8 files root) không ai import |
| **Duplication** | 🟡 High | `conversation_memory.py` tồn tại ở cả root và core/ |
| **File rác** | 🟡 Medium | `nul`, copy.env, .coverage, backup files |
| **Root sprawl** | 🟡 Medium | 15 .py files ở root, chỉ 5 đang dùng |
| **Frontend monolith** | 🟢 Low | index.html 161KB single file |
| **No auth** | 🟢 Low | Planned cho v2.6.0 |

---

## 6. Cấu Trúc Thư Mục Đề Xuất

### Option A: Minimal Cleanup (Ít thay đổi, ít rủi ro)

```
rag_vi_cpu_full/
├── index_and_run.py          # Giữ nhưng tách logic ra
├── app_config.py             # Giữ nguyên
├── kb_manager.py             # Giữ nguyên
├── rag_debugger.py           # Giữ nguyên
├── rag_logger.py             # Giữ nguyên
├── model_performance_tracker.py # Giữ nguyên
│
├── core/                     # Giữ nguyên
├── routes/                   # Tách ask.py
├── tests/
├── utils/
├── adapters/
├── pipelines/
├── prompts/
├── config/
├── scripts/
├── static/
├── models/
├── data/
├── index/
├── docs/
│
└── _archive/                 # Di chuyển 8 dead files vào đây
    ├── analytics.py
    ├── batch_processor.py
    ├── conversation_memory.py (root version)
    ├── deduplication.py
    ├── enhanced_features.py
    ├── metadata_enhancer.py
    ├── server_integration.py
    ├── streaming_handler.py
    └── streaming_llama.py
```

**Pros:** Ít rủi ro, nhanh, không ảnh hưởng import
**Cons:** Không giải quyết god file, root vẫn có nhiều file

### Option B: Moderate Refactor (Tách module, trung bình rủi ro)

```
rag_vi_cpu_full/
├── index_and_run.py          # Slim (~200 LOC): chỉ startup + route mount
│
├── core/                     # Core engine (giữ nguyên + thêm)
│   ├── config_values.py
│   ├── rag_context.py
│   ├── search.py
│   ├── pipeline_orchestrator.py  # MỚI: tách từ index_and_run + ask.py
│   ├── model_initializer.py     # MỚI: tách từ index_and_run
│   └── ... (giữ nguyên)
│
├── infrastructure/           # MỚI: tách từ root
│   ├── app_config.py         # Di chuyển từ root
│   ├── kb_manager.py         # Di chuyển từ root
│   ├── rag_debugger.py       # Di chuyển từ root
│   ├── rag_logger.py         # Di chuyển từ root
│   └── model_performance_tracker.py # Di chuyển từ root
│
├── routes/
│   ├── ask.py                # Slim (~300 LOC): chỉ endpoint logic
│   ├── ask_pipeline.py       # MỚI: RAG pipeline execution
│   └── ... (giữ nguyên)
│
├── tests/
├── utils/
├── adapters/
├── pipelines/
├── prompts/
├── config/
├── scripts/
├── static/
├── models/
├── data/
├── index/
└── docs/
```

**Pros:** Cấu trúc rõ ràng, mỗi file <200 LOC, separation of concerns
**Cons:** Cần update nhiều import paths, risk regression

### Option C: Full Restructure (Chuyên nghiệp, rủi ro cao)

```
rag_vi_cpu_full/
├── main.py                   # Slim entry point
├── app/
│   ├── __init__.py
│   ├── server.py             # FastAPI app creation
│   ├── startup.py            # Model loading, initialization
│   ├── config/
│   │   ├── settings.py       # RAGConfig
│   │   ├── helpers.py
│   │   └── intents.yaml
│   ├── core/
│   │   ├── search/
│   │   │   ├── hybrid.py
│   │   │   ├── async_search.py
│   │   │   └── rrf_fusion.py
│   │   ├── rag/
│   │   │   ├── pipeline.py
│   │   │   ├── context.py
│   │   │   └── cache.py
│   │   ├── nlp/
│   │   │   ├── text_processing.py
│   │   │   ├── chunking.py
│   │   │   └── query.py
│   │   └── evaluation/
│   │       ├── crag.py
│   │       ├── validator.py
│   │       └── legal_graph.py
│   ├── routes/
│   ├── adapters/
│   ├── pipelines/
│   └── infrastructure/
│       ├── logging.py
│       ├── debugging.py
│       ├── kb_manager.py
│       └── model_tracker.py
├── prompts/
├── static/
├── tests/
├── models/
├── data/
├── index/
└── docs/
```

**Pros:** Kiến trúc enterprise-grade, domain-driven
**Cons:** Thay đổi lớn, mọi import path thay đổi, risk cao, cần re-test toàn bộ

---

## 7. Khuyến Nghị (Recommended: Option A + Partial B)

### Phase 1: Cleanup (ngay lập tức, 0 rủi ro)
1. Xóa file rác: `nul`, `" - Copy.env"`, `tools/` stubs, `debug/` empty dir
2. Gitignore: `.coverage`, `node_modules/`, `*.backup`
3. Di chuyển 8 dead files vào `_archive/`
4. Xác nhận `streaming_llama.py` circular import → xóa

### Phase 2: Tách God Files (trung bình rủi ro)
1. Tách `index_and_run.py` (1634→~300 LOC):
   - `core/model_initializer.py` - model loading
   - `core/pipeline_orchestrator.py` - RAG pipeline logic
2. Tách `routes/ask.py` (1339→~400 LOC):
   - Di chuyển pipeline execution vào `core/pipeline_orchestrator.py`

### Phase 3: Cải thiện (tùy chọn)
1. Di chuyển 5 root files vào `infrastructure/` package
2. Tách `core/cache.py` thành sub-modules
3. Update docs phản ánh cấu trúc mới

---

## 8. Bản Đồ File Chi Tiết

### core/ (27 modules - LÕI HỆ THỐNG)

| Module | LOC | Chức năng | Trạng thái |
|--------|-----|-----------|-----------|
| `__init__.py` | 234 | Package exports | ✅ |
| `config_values.py` | 166 | RAGConfig singleton | ✅ |
| `config_helpers.py` | 65 | safe_* helper functions | ✅ |
| `rag_context.py` | 427 | DI container | ⚠️ >200 LOC |
| `constants.py` | 146 | Regex, keywords | ✅ |
| `search.py` | 267 | Hybrid search | ⚠️ >200 LOC |
| `async_search.py` | 154 | Parallel search | ✅ |
| `async_utils.py` | 190 | Async utilities | ✅ |
| `rrf_fusion.py` | 221 | RRF multi-query | ⚠️ >200 LOC |
| `crag_evaluation.py` | 291 | CRAG-lite | ⚠️ >200 LOC |
| `legal_graph.py` | 473 | Graph RAG | ⚠️ >200 LOC |
| `cache.py` | 541 | Multi-tier cache | 🔴 >200 LOC |
| `context.py` | 383 | Context formatting | ⚠️ >200 LOC |
| `chunking.py` | 265 | Legal chunking | ⚠️ >200 LOC |
| `query.py` | 323 | Query expansion | ⚠️ >200 LOC |
| `text_processing.py` | 214 | Text utils | ⚠️ >200 LOC |
| `detection.py` | 137 | Intent detection | ✅ |
| `health.py` | 328 | Health checks | ⚠️ >200 LOC |
| `intent_classifier.py` | 274 | Intent classify | ⚠️ >200 LOC |
| `kb_utils.py` | 193 | KB utilities | ✅ |
| `model_loader.py` | 183 | Model paths | ✅ |
| `prompt_manager.py` | 238 | Prompt templates | ⚠️ >200 LOC |
| `qa.py` | 40 | QA matching | ✅ |
| `response_validator.py` | 209 | Response quality | ⚠️ >200 LOC |
| `responses.py` | 225 | API responses | ⚠️ >200 LOC |
| `semantic_router.py` | 239 | Intent routing | ⚠️ >200 LOC |
| `conversation_memory.py` | 351 | Session memory | ⚠️ >200 LOC |

### routes/ (10 modules - API LAYER)

| Module | LOC | Endpoints | Trạng thái |
|--------|-----|-----------|-----------|
| `ask.py` | 1339 | /ask, /ask/stream | 🔴 GOD FILE |
| `system.py` | 724 | /system/* | 🔴 >200 LOC |
| `api_v1.py` | 526 | /api/v1/* | ⚠️ >200 LOC |
| `knowledge_base.py` | 474 | /kbs/* | ⚠️ >200 LOC |
| `debug.py` | 455 | /debug/* | ⚠️ >200 LOC |
| `state.py` | 414 | AppState singleton | ⚠️ >200 LOC |
| `models.py` | 319 | /models/* | ⚠️ >200 LOC |
| `analytics.py` | 315 | /api/analytics/* | ⚠️ >200 LOC |
| `prompts.py` | 93 | /prompts/* | ✅ |
| `__init__.py` | 26 | - | ✅ |

### Các Package Phụ

| Package | Files | LOC | Trạng thái |
|---------|-------|-----|-----------|
| `utils/` | 4 | 712 | ✅ |
| `adapters/` | 2 | 393 | ✅ |
| `pipelines/` | 7 | 309 | ✅ |
| `tests/` | 17 | 4,286 | ✅ |
| `scripts/` | 4 | ~600 | ✅ |

---

## 9. Singletons Map

```
RAGConfig (core/config_values.py)
    ↓ được dùng bởi
RAGContext (core/rag_context.py)
    ↓ bridge qua
AppState (routes/state.py)
    ↓ được dùng bởi
├── routes/ask.py
├── routes/api_v1.py
├── routes/analytics.py
├── routes/debug.py
├── routes/knowledge_base.py
├── routes/models.py
├── routes/system.py
└── routes/prompts.py

Các Singleton độc lập:
├── RAGCache (core/cache.py)
├── PromptManager (core/prompt_manager.py)
├── ConversationManager (core/conversation_memory.py)
├── SemanticRouter (core/semantic_router.py)
├── IntentClassifier (core/intent_classifier.py)
├── ResponseValidator (core/response_validator.py)
└── ModelTracker (model_performance_tracker.py)
```

---

## 10. RAG Pipeline Flow Chi Tiết

```
User Query
    │
    ▼
[1] Request Validation (Pydantic AskReq)
    │
    ▼
[2] Session Memory Load (ConversationManager)
    │
    ▼
[3] Intent Classification (IntentClassifier → 5 intents)
    │
    ▼
[4] Pipeline Selection (SemanticRouter → Pipeline)
    │
    ▼
[5] Cache Check (RAGCache: Exact → Semantic)
    │   ├── HIT → Return cached
    │   └── MISS ↓
    ▼
[6] Query Processing (normalize, expand, detect)
    │
    ▼
[7] Hybrid Search (FAISS semantic ∥ BM25 keyword)
    │   ├── Optional: RRF Fusion (multi-query variants)
    │   └── Optional: Graph RAG (legal entity traversal)
    │
    ▼
[8] Role/Rank Boost (metadata boosting)
    │
    ▼
[9] Reranking (BGE cross-encoder, batch=16, FP16)
    │
    ▼
[10] Context Formatting (token limit, dedup, filtering)
    │
    ▼
[11] Prompt Rendering (PromptManager → YAML template)
    │
    ▼
[12] LLM Generation (Qwen2.5-3B GGUF, streaming/sync)
    │
    ▼
[13] Response Cleaning + Validation (ResponseValidator)
    │   ├── Citation check
    │   ├── Hallucination risk assessment
    │   └── Echo detection
    │
    ▼
[14] Session Save (ConversationManager → disk)
    │
    ▼
Return to User
```

---

## 11. Unresolved Questions

1. **8 dead files**: Cần xác nhận lần cuối trước khi archive - có thể chúng được import dynamically (exec/importlib)?
2. **`streaming_llama.py`** tự import chính nó - đây là bug hay intentional?
3. **Frontend `index.html` 161KB** - có plan tách thành components không?
4. **`model_performance.json` 1.6MB** - file data có nên gitignore?
5. **`conversation_memory.py` root vs core/** - nội dung khác nhau ra sao? Cái nào canonical?
6. **Docs accuracy** - nhiều docs ghi ~31,000 LOC nhưng thực tế Python code ~25,400 LOC (chênh do tính cả frontend?)
