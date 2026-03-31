# Phân Tích Toàn Diện & Tinh Gọn Dự Án - Chuẩn Bị Bàn Giao

**Ngày:** 2026-02-26
**Mục tiêu:** Xác định file/thư mục thừa, đề xuất loại bỏ để tinh gọn dự án cho việc bàn giao, báo cáo, copy sang máy khác chạy.

---

## 1. TỔNG QUAN HIỆN TRẠNG

| Hạng mục | Kích thước | Ghi chú |
|----------|-----------|---------|
| **Toàn bộ dự án** | ~11.5 GB | Chủ yếu do models/ |
| `models/` | **10.5 GB** | ML model weights |
| `node_modules/` | 19 MB | NPM packages (chỉ dùng cho baocao/) |
| `_archive/` | 510 KB | Dead code đã archive |
| `plans/` | 2.7 MB | Plans + 85 reports |
| `docs/` | 3.8 MB | Docs (3MB là .pptx) |
| `.venv/` | ~500 MB+ | Python venv |
| `__pycache__/` | 416 KB | Bytecode cache |
| `.pytest_cache/` | 35 KB | Test cache |
| `.coverage` | 52 KB | Coverage data |
| Source code thực tế | ~2 MB | Python + HTML + config |

---

## 2. FILE/THƯ MỤC NÊN XÓA HOÀN TOÀN

### 2.1 Artifacts & Cache (tự sinh lại khi chạy)

| Thư mục/File | Size | Lý do xóa |
|-------------|------|-----------|
| `.venv/` | ~500 MB | Tạo lại bằng `pip install -r requirements.in` |
| `__pycache__/` (root + core/) | 416 KB | Python tự tạo lại |
| `.pytest_cache/` | 35 KB | Pytest tự tạo lại |
| `.coverage` | 52 KB | Coverage data, tạo lại khi chạy test |
| `node_modules/` | 19 MB | NPM, tạo lại bằng `npm install` (nhưng thực ra không cần) |
| `nul` | 0 B | Windows artifact, vô nghĩa |
| `model_performance.json` | 1.7 MB | Runtime data, tạo lại khi chạy |
| `performance_test_results.json` | 446 B | Test output |
| `debug/` (2 JSON files) | 312 KB | Debug session logs cũ |
| `conversation_history/` | 0 | Thư mục rỗng |

**Tiết kiệm: ~520 MB**

### 2.2 Thư mục Development Tools (không cần cho bàn giao)

| Thư mục/File | Size | Lý do xóa |
|-------------|------|-----------|
| `.claude/` | 68 KB | Claude Code config, IDE-specific |
| `.vscode/` | nhỏ | VS Code settings, IDE-specific |
| `.git/` | ~50 MB | Git history (không cần nếu chỉ copy) |
| `package.json` | 2 KB | NPM config (không dùng trong Python project) |
| `package-lock.json` | 30 KB | NPM lock file |

### 2.3 Archive (dead code, đã deprecated)

| Thư mục/File | Size | Lý do xóa |
|-------------|------|-----------|
| **`_archive/`** | **510 KB** | Toàn bộ là code cũ: streaming_handler, conversation_memory, deduplication, analytics, batch_processor, enhanced_features, index_and_run backups, system_prompt cũ (v2-v5, Save, Copy), requirements_Old.txt, csv cũ |

**Khuyến nghị: XÓA TOÀN BỘ `_archive/`** - Không có gì còn giá trị.

### 2.4 Plans & Reports (không cần cho production)

| Thư mục/File | Size | Lý do |
|-------------|------|-------|
| `plans/reports/` | ~750 KB | 85 file báo cáo agent (brainstorm, code-review, debug, scout...) |
| `plans/archive/` | ~500 KB | 11 plan directories cũ đã hoàn thành |
| `plans/260212-*/` | ~500 KB | 3 plan directories (có thể giữ nếu cần tham khảo) |

**Khuyến nghị:** Nếu bàn giao kỹ thuật → giữ `plans/`. Nếu chỉ bàn giao sản phẩm → xóa toàn bộ `plans/`.

### 2.5 Docs thừa

| File/Thư mục | Size | Lý do |
|-------------|------|-------|
| `docs/presentations/progress-report-presentation.pptx` | **3.0 MB** | File trình bày cũ, chiếm 80% dung lượng docs/ |
| `docs/journals/` | 16 KB | Development journals (nhật ký dev) |
| `docs/phases/` | 52 KB | Phase planning docs (đã hoàn thành) |
| `docs/reports/` | 28 KB | Reports cũ |
| `docs/analysis/codebase-analysis.md` | 227 KB | Phân tích cũ |
| `docs/LenhChay.txt` | nhỏ | Ghi chú chạy lệnh (đã có README) |
| `docs/README.md` | nhỏ | README cho docs/ (thừa) |
| `docs/UPGRADE_RECOMMENDATIONS.md` | nhỏ | Khuyến nghị upgrade cũ |

### 2.6 Models không dùng

Dự án hiện tại cấu hình sử dụng:
- **LLM:** `Arcee-VyLinh.Q4_K_M.gguf` (2.0 GB)
- **Embedding:** `vietnamese-bi-encoder` (517 MB)
- **Reranker:** `bge-reranker-v2-m3` (2.2 GB)

**Models KHÔNG dùng và có thể xóa:**

| File/Thư mục | Size | Lý do |
|-------------|------|-------|
| `models/model/Arcee-VyLinh.IQ4_XS.gguf` | **1.8 GB** | Phiên bản IQ4 thay thế, không dùng |
| `models/model/qwen2.5-1.5b-instruct-q4_k_m.gguf` | **1.1 GB** | Model Qwen, không dùng |
| `models/model/vi-qwen2-1.5b-rag-q4_k_m.gguf` | **941 MB** | Model Vi-Qwen, không dùng |
| `models/embedding/emb_e5_small/` | **1.9 GB** | E5 small, không dùng |
| `models/embedding/sentence-transformers__all-MiniLM-L6-v2/` | **88 MB** | MiniLM, không dùng |

**Tiết kiệm: ~5.8 GB** (hơn 50% dung lượng models!)

---

## 3. CẤU TRÚC TINH GỌN ĐỀ XUẤT

### 3.1 Bản "Production" (chỉ để chạy)

```
rag_vi_cpu_full/
├── index_and_run.py              # Entry point
├── app_config.json               # Runtime config
├── system_prompt_vi_v6.txt       # System prompt
├── requirements.in               # Dependencies
├── requirements-optional.txt     # Optional deps
├── Dockerfile                    # Docker
├── docker-compose.yml
├── README.md                     # Hướng dẫn
├── CLAUDE.md                     # AI instructions
├── .env                          # ⚠ Config (copy riêng, KHÔNG commit)
├── .gitignore
│
├── core/                         # Core engine (36 modules) ✅ GIỮ NGUYÊN
├── routes/                       # API routes (14 modules) ✅ GIỮ NGUYÊN
├── pipelines/                    # RAG pipelines (7 files) ✅ GIỮ NGUYÊN
├── adapters/                     # LangChain adapter ✅ GIỮ NGUYÊN
├── utils/                        # Utilities ✅ GIỮ NGUYÊN
├── prompts/                      # Prompt templates ✅ GIỮ NGUYÊN
├── config/                       # Intent config ✅ GIỮ NGUYÊN
├── scripts/                      # Utility scripts ✅ GIỮ NGUYÊN
├── static/                       # Frontend ✅ GIỮ NGUYÊN
│
├── data/chucdanh/                # Source PDF ✅ GIỮ
├── index/chucdanh/               # FAISS/BM25 index ✅ GIỮ (hoặc rebuild)
│
├── models/                       # CHỈ GIỮ MODELS ĐANG DÙNG
│   ├── model/
│   │   └── Arcee-VyLinh.Q4_K_M.gguf    # 2.0 GB ✅
│   ├── embedding/
│   │   └── vietnamese-bi-encoder/        # 517 MB ✅
│   └── bge-reranker-v2-m3/              # 2.2 GB ✅
│
├── tests/                        # Tests ✅ GIỮ NGUYÊN
└── docs/                         # Docs (tinh gọn) ✅
```

### 3.2 Bản "Bàn giao đầy đủ" (có docs + tests)

Giống bản Production + giữ thêm:
- `docs/` (đầy đủ, có thể bỏ `presentations/`, `journals/`, `phases/`)
- `tests/` (đầy đủ)
- `examples/` (LangChain example)
- `docker/` (Prometheus config)

---

## 4. BẢNG TỔNG HỢP - HÀNH ĐỘNG CỤ THỂ

### ❌ XÓA (An toàn, không ảnh hưởng chạy)

| # | Item | Size | Mức ưu tiên |
|---|------|------|-------------|
| 1 | `.venv/` | ~500 MB | ⭐⭐⭐ |
| 2 | `models/model/Arcee-VyLinh.IQ4_XS.gguf` | 1.8 GB | ⭐⭐⭐ |
| 3 | `models/model/qwen2.5-1.5b-instruct-q4_k_m.gguf` | 1.1 GB | ⭐⭐⭐ |
| 4 | `models/model/vi-qwen2-1.5b-rag-q4_k_m.gguf` | 941 MB | ⭐⭐⭐ |
| 5 | `models/embedding/emb_e5_small/` | 1.9 GB | ⭐⭐⭐ |
| 6 | `models/embedding/sentence-transformers__all-MiniLM-L6-v2/` | 88 MB | ⭐⭐⭐ |
| 7 | `_archive/` | 510 KB | ⭐⭐⭐ |
| 8 | `node_modules/` | 19 MB | ⭐⭐⭐ |
| 9 | `__pycache__/` (tất cả) | 416 KB | ⭐⭐ |
| 10 | `.pytest_cache/` | 35 KB | ⭐⭐ |
| 11 | `.coverage` | 52 KB | ⭐⭐ |
| 12 | `nul` | 0 B | ⭐⭐ |
| 13 | `debug/` | 312 KB | ⭐⭐ |
| 14 | `conversation_history/` | 0 | ⭐⭐ |
| 15 | `model_performance.json` | 1.7 MB | ⭐⭐ |
| 16 | `performance_test_results.json` | 446 B | ⭐⭐ |

**Tổng tiết kiệm ước tính: ~6.8 GB**

### ⚠️ TÙY CHỌN (Xóa nếu không cần tham khảo)

| # | Item | Size | Ghi chú |
|---|------|------|---------|
| 17 | `plans/` (toàn bộ) | 2.7 MB | Development history, không cần cho production |
| 18 | `docs/presentations/` | 3.0 MB | File PPTX cũ |
| 19 | `docs/journals/` | 16 KB | Nhật ký dev |
| 20 | `docs/phases/` | 52 KB | Phase docs cũ |
| 21 | `docs/reports/` | 28 KB | Reports cũ |
| 22 | `docs/analysis/` | 272 KB | Phân tích codebase |
| 23 | `.claude/` | 68 KB | Claude Code config |
| 24 | `.vscode/` | nhỏ | VS Code config |
| 25 | `.git/` | ~50 MB | Git history |
| 26 | `package.json` + `package-lock.json` | 32 KB | NPM (không dùng) |
| 27 | `examples/` | 4 KB | Example code |
| 28 | `rag_log_config.json` | 470 B | Tạo lại tự động |

### ✅ GIỮ LẠI (Cần thiết)

- `core/` - Core engine
- `routes/` - API routes
- `pipelines/` - RAG pipelines
- `adapters/` - LangChain adapter
- `utils/` - Utilities
- `prompts/` - Prompt templates
- `config/` - Intent config
- `scripts/` - Utility scripts
- `static/` - Frontend HTML/JS
- `tests/` - Test suite
- `data/` - Source PDF
- `index/` - Pre-built FAISS index (tiết kiệm thời gian build)
- `docker/`, `Dockerfile`, `docker-compose.yml` - Docker config
- `models/model/Arcee-VyLinh.Q4_K_M.gguf` - LLM đang dùng
- `models/embedding/vietnamese-bi-encoder/` - Embedding đang dùng
- `models/bge-reranker-v2-m3/` - Reranker đang dùng
- `index_and_run.py`, `app_config.json`, `requirements.in`, `.env`, `.gitignore`, `README.md`, `system_prompt_vi_v6.txt`
- `docs/` (core docs: code-standards, system-architecture, project-overview-pdr, codebase-summary, project-roadmap, CHANGELOG, API_REFERENCE, USER_GUIDE, INSTALLATION, DEVELOPER_GUIDE, MODULES, DASHBOARDS)

---

## 5. LỆNH XÓA NHANH

```bash
cd d:/NCKH_2025/rag_vi_cpu_full

# === BƯỚC 1: Xóa cache & artifacts ===
rm -rf .venv/ __pycache__/ .pytest_cache/ .coverage node_modules/ nul
rm -rf debug/ conversation_history/
rm -f model_performance.json performance_test_results.json

# === BƯỚC 2: Xóa archive (dead code) ===
rm -rf _archive/

# === BƯỚC 3: Xóa models không dùng (TIẾT KIỆM ~5.8 GB) ===
rm -f models/model/Arcee-VyLinh.IQ4_XS.gguf
rm -f models/model/qwen2.5-1.5b-instruct-q4_k_m.gguf
rm -f models/model/vi-qwen2-1.5b-rag-q4_k_m.gguf
rm -rf models/embedding/emb_e5_small/
rm -rf models/embedding/sentence-transformers__all-MiniLM-L6-v2/

# === BƯỚC 4 (TÙY CHỌN): Xóa development artifacts ===
rm -rf plans/
rm -rf .claude/ .vscode/
rm -f package.json package-lock.json
rm -rf docs/presentations/ docs/journals/ docs/phases/ docs/reports/ docs/analysis/
rm -f docs/LenhChay.txt docs/README.md docs/UPGRADE_RECOMMENDATIONS.md

# === BƯỚC 5 (TÙY CHỌN): Xóa git history ===
rm -rf .git/
```

---

## 6. KÍCH THƯỚC SAU KHI TINH GỌN

| Kịch bản | Kích thước ước tính |
|-----------|-------------------|
| Chỉ xóa cache + models thừa (Bước 1-3) | **~4.7 GB** (giảm từ 11.5 GB) |
| + Xóa plans, docs thừa (Bước 4) | **~4.6 GB** |
| + Xóa .git (Bước 5) | **~4.55 GB** |
| Không tính models (chỉ source code) | **~5 MB** |

---

## 7. CHECKLIST BÀN GIAO

- [ ] Xóa `.venv/`, cache, artifacts
- [ ] Xóa `_archive/`
- [ ] Xóa models không dùng (5.8 GB)
- [ ] Verify `.env` có đúng config cho máy mới
- [ ] Copy `models/` (3 models đang dùng: ~4.7 GB)
- [ ] Trên máy mới: `python -m venv .venv && pip install -r requirements.in`
- [ ] Trên máy mới: `python index_and_run.py` để verify
- [ ] (Optional) Rebuild index: `python index_and_run.py --build-index --kb default`

---

## Unresolved Questions

1. **Có cần giữ `examples/`?** — Chỉ 1 file langchain_integration.py (4 KB), hữu ích nếu người nhận muốn tích hợp LangChain
2. **Có cần giữ `docker/` + Docker files?** — Phụ thuộc máy đích có dùng Docker không
3. **Models nào cần giữ cho demo?** — Hiện chỉ dùng Arcee-VyLinh Q4_K_M, nhưng nếu muốn benchmark cần giữ thêm
4. **`plans/` có giá trị tham khảo?** — 85 reports ghi lại quá trình phát triển, có thể hữu ích cho báo cáo NCKH
