# HVHQ RAG Assistant - Chatbot RAG tiếng Việt (Zero-PyTorch CPU)

## Học viện Hải quân Việt Nam

Hệ thống trợ lý AI hỏi đáp quy chế/văn bản nội bộ, chạy **hoàn toàn offline** trên **CPU**, ưu tiên **tiếng Việt**, tối ưu cho máy văn phòng **Windows 10/11 LAN 8 GB RAM**.

**Phiên bản:** V7.2 | **Cập nhật:** 2026-12-28

---

## Tính Năng Chính (V7.1)

### Kiến trúc Zero-PyTorch nhẹ cho CPU 8 GB RAM
- **ONNX Runtime INT8** ([`core/onnx_embedding.py`](core/onnx_embedding.py), [`core/onnx_reranker.py`](core/onnx_reranker.py)): không cần PyTorch/`transformers`/`FlagEmbedding`; dynamic padding, length-sorted micro-batching (`batch_size=4`), `ORT_SEQUENTIAL`, `allow_spinning="0"`, tự chia `ORT_NUM_THREADS` và cờ Lite `ORT_DISABLE_MEM_ARENA=1`.
- **BM25S mmap không pickle** ([`core/bm25_index.py`](core/bm25_index.py)): dual-field tokenization tiếng Việt (`đ→d`), `allow_pickle=False`, `mmap=True`, fail-closed qua `ALLOW_LEGACY_BM25_PICKLE=0`.
- **`llama-server` HTTP sidecar** ([`core/llama_server_client.py`](core/llama_server_client.py)): chạy tách tiến trình khỏi FastAPI, KV cache `q8_0`, một slot, prompt cache giới hạn 256 MB, tắt chế độ suy luận, `cache_prompt: true`, split `httpx.Timeout`/`Limits`.

### Chất lượng Retrieval & Chunking 0%-loss
- **DOCX 0%-loss chunking** ([`core/chunking.py`](core/chunking.py)): giữ bảng biểu, công thức OMML, lời mở đầu, cấu trúc `Chương`/`Mục`/`Điều` (`DEFAULT_CHUNK_SIZE=900`), title-scoped role/rank.
- **Contextual Indexing mặc định bật** (`CONTEXTUAL_INDEXING_ENABLED=true`): làm giàu metadata khi index mà không làm bẩn nội dung trích dẫn.
- **Xếp hạng theo cấu trúc** ([`core/structural_search.py`](core/structural_search.py)): tiêu đề Điều là một tín hiệu riêng, câu hỏi nêu số Điều/khoản hoặc hỏi định nghĩa được đưa thẳng về đúng chỗ.
- **Parent-Child Expansion** ([`core/parent_child_expander.py`](core/parent_child_expander.py)): mở rộng các đoạn con về ngữ cảnh Điều gốc theo truy vấn (`PARENT_CHILD_EXPANSION_ENABLED=true`).
- **Adaptive Fast-Path** ([`core/adaptive_fast_path.py`](core/adaptive_fast_path.py)): bỏ qua reranker khi kết quả FAISS/BM25/số Điều khớp độ tin cậy cao (`ADAPTIVE_FAST_PATH_ENABLED=true`).
- **Single query encode & Streaming Cache**: encode truy vấn 1 lần qua `RAGCache` → `resolve_kb` → canonical QA → `hybrid_search`; bật `RAGCache` và `_StreamingSanitizer` trên `/ask/stream`.
- **Multi-KB, Prompt Templates (9 YAML), Conversation Memory, Intent Classifier, Response Validator**: giữ nguyên hệ thống quản lý tri thức đa kho, 9 template hot-reload và hậu kiểm hallucination/citation.

### API, Vận hành & Bảo mật
- **13 FastAPI routers** (`/ask`, `/ask/stream`, `/kbs/*`, `/models`, `/prompts/*`, `/api/v1/*`, `/api/analytics/*`, `/debug/*`, `/config/*`, `/logging/*`, `/system/*`, `/embedding/*`, `/migration/*`).
- **Health probes & Prometheus metrics**: `/api/v1/health/live`, `/api/v1/health/ready` (trả `503` khi `llama-server`/model chưa sẵn sàng), `/api/v1/metrics`.
- **Hardening**: `require_admin` (`Authorization: Bearer <HVHQ_ADMIN_TOKEN>`, so sánh SHA-256 constant-time), `GET /models` ẩn đường dẫn tuyệt đối, SSRF allowlist `LLAMA_SERVER_ALLOWED_HOSTS`, ZIP-bomb guard (`MAX_ZIP_ENTRIES=1000`, `MAX_TOTAL_SIZE=64 MB`), `nh3` + `DOMPurify 3.5.1` (`static/libs/purify.min.js`), security headers (`nosniff`, `DENY`, `no-referrer`), rate limiting SQLite (`503` khi locked).
- **Lưu ý đang hoãn:** phần nhập/gửi Bearer Token trên giao diện web (`static/*.html`) tạm hoãn sang đợt sau; backend đã enforce `require_admin` cho các endpoint quản trị.

---

## Độ chính xác V7.2

Chỉ số chính: **đáp án có nằm trong đoạn văn gửi cho LLM hay không**, đo qua đúng luồng `/ask` ([`scripts/eval_context.py`](scripts/eval_context.py)).

| Bộ câu hỏi | V7.1 | V7.2 |
|---|--:|--:|
| Holdout, nửa `test` không dùng khi chỉnh (47 câu) | 53,2% | **85,1%** |
| Holdout, nửa `dev` (47 câu) | 70,2% | **87,2%** |
| Golden cũ (61 câu có đáp án) | 73,8% | **88,5%** |

Số này đo **không có model embedding và reranker thật** (thay bằng TF-IDF băm), nên là mức sàn của phần tìm kiếm, chưa phải chất lượng câu trả lời. Con số 96,7% của V7.1 đo trên bộ câu đã dùng để viết luật và không đi qua bước cắt ngữ cảnh.

```bash
python scripts/eval_context.py                      # không cần model
python scripts/download_models.py --profile compare # máy có mạng
python scripts/eval_context.py --emb models/embedding/bekko-embedding-v1-a25m --emb models/embedding/bge-m3 \
    --reranker none --reranker models/reranker/gte-multilingual-reranker-base
```

---

## Quick Start (Windows LAN 8 GB RAM, CPU-only)

Xem checklist đầy đủ tại [docs/DEPLOY_WINDOWS_8GB_V7.md](docs/DEPLOY_WINDOWS_8GB_V7.md).

### 1. Yêu cầu hệ thống
- **OS:** Windows 10/11 (64-bit) hoặc Linux (Ubuntu 20.04+/22.04+)
- **Python:** 3.11 – 3.12
- **CPU:** 4+ cores hỗ trợ AVX2
- **RAM:** **8 GB** (Standard mode ~5.4 GB peak; Lite mode 4–6 GB ~3.8–4.5 GB với `CTX_LEN=2048`, `PRELOAD_RERANKER=false`, `ORT_DISABLE_MEM_ARENA=1`)

### 2. Cài đặt Zero-PyTorch

```powershell
# Tạo venv & cài manifest nhẹ (không cần torch / gcc)
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements-zero-torch.txt
```

*(Triển khai offline không Internet: tạo `wheelhouse\` trên máy có mạng rồi cài với `--no-index --find-links wheelhouse` — xem [docs/DEPLOY_WINDOWS_8GB_V7.md](docs/DEPLOY_WINDOWS_8GB_V7.md).)*

### 3. Cấu hình & Models

```powershell
copy .env.example .env
.venv\Scripts\python.exe scripts\generate-admin-token.py
```

Chuẩn bị:
- `bin\llama-server.exe` + `models\model\Qwen3.5-2B-Q4_K_M.gguf` (khuyến nghị 8 GB RAM) hoặc `Qwen2.5-3B-Instruct-Q4_K_M.gguf`
- `models\embedding\bekko-embedding-v1-a25m\` (`model_quantized.onnx` + `tokenizer.json`)
- `models\reranker\gte-multilingual-reranker-base\` (`model_quantized.onnx` + `tokenizer.json`)

### 4. Rebuild `.bm25s`, kiểm tra & khởi chạy

```powershell
# Kiểm tra môi trường, rebuild .bm25s và chạy benchmark 68 câu
.\scripts\verify_v7_deploy.ps1 `
  -LlamaServerExe ".\bin\llama-server.exe" `
  -GgufModel ".\models\model\Qwen3.5-2B-Q4_K_M.gguf" `
  -EmbModelDir ".\models\embedding\bekko-embedding-v1-a25m" `
  -RerankerModelDir ".\models\reranker\gte-multilingual-reranker-base"

# Khởi chạy llama-server sidecar + FastAPI (http://localhost:8000)
.\scripts\start_v7_zero_torch.ps1 `
  -LlamaServerExe ".\bin\llama-server.exe" `
  -GgufModel ".\models\model\Qwen3.5-2B-Q4_K_M.gguf" `
  -EmbModelDir ".\models\embedding\bekko-embedding-v1-a25m" `
  -RerankerModelDir ".\models\reranker\gte-multilingual-reranker-base"
```

Chạy thủ công (dev / Linux):

```bash
python index_and_run.py --build-index --kb default
python index_and_run.py
# Mở http://localhost:8000
```

---

## Cấu Hình `.env` Mẫu (V7.1 — 8 GB RAM)

```env
LLM_BACKEND=llama_server
LLAMA_SERVER_URL=http://127.0.0.1:8081
LLAMA_SERVER_ALLOWED_HOSTS=127.0.0.1,localhost,::1
LLM_MODEL_PROFILE=qwen3

EMBEDDING_BACKEND=onnx
RERANKER_BACKEND=onnx
ONNX_QUANT_PREFERENCE=int8

CTX_LEN=4096
LLM_N_BATCH=512
LLM_USE_MMAP=true
LLM_USE_MLOCK=false
LLM_KV_CACHE_TYPE=q8_0

CONTEXTUAL_INDEXING_ENABLED=true
PARENT_CHILD_EXPANSION_ENABLED=true
ADAPTIVE_FAST_PATH_ENABLED=true
HYBRID_ALPHA=0.65
BM25_BOOST=1.0
RERANKER_MAX_CANDIDATES=10
MAX_CONTEXT_TOKENS=2048

ALLOW_LEGACY_BM25_PICKLE=0
RAG_LOG_REDACT_QUERIES=1
RAG_DEBUG_PERSIST=0
HOST=0.0.0.0
PORT=8000
```

Danh sách đầy đủ tham số và mặc định trong [`core/config_values.py`](core/config_values.py): xem [docs/config-parameters-reference.md](docs/config-parameters-reference.md).

---

## Tài Liệu

| Document | Mô tả |
|----------|-------|
| [docs/DEPLOY_WINDOWS_8GB_V7.md](docs/DEPLOY_WINDOWS_8GB_V7.md) | **Checklist triển khai offline Windows LAN 8 GB RAM** |
| [docs/README.md](docs/README.md) | Mục lục toàn bộ tài liệu |
| [docs/INSTALLATION.md](docs/INSTALLATION.md) | Hướng dẫn cài đặt, cấu hình, Docker & bảo mật |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Hướng dẫn sử dụng cho người dùng cuối |
| [docs/config-parameters-reference.md](docs/config-parameters-reference.md) | Tham chiếu đầy đủ biến môi trường & luồng RAG |
| [docs/system-architecture.md](docs/system-architecture.md) | Kiến trúc hệ thống V7.1 & sơ đồ pipeline |
| [docs/codebase-summary.md](docs/codebase-summary.md) | Tổng quan cấu trúc mã nguồn & module |
| [docs/MODULES.md](docs/MODULES.md) / [docs/MODULES-routes.md](docs/MODULES-routes.md) | Chi tiết `core/` và `routes/` |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) / [docs/API_REFERENCE-extended.md](docs/API_REFERENCE-extended.md) | Tài liệu API |
| [docs/project-roadmap.md](docs/project-roadmap.md) | Lộ trình & lịch sử phiên bản |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | Nhật ký thay đổi |

---

## Cấu Trúc Dự Án

```text
rag_vi_cpu_full/
├── index_and_run.py            # Entry point — CLI, startup orchestration (~737 LOC)
├── requirements-zero-torch.txt # Manifest CPU nhẹ (17 gói, không PyTorch)
├── requirements.txt            # Manifest đầy đủ (legacy PyTorch / llama-cpp-python)
├── core/                       # Core engine (94 file .py gồm các subpackage)
├── routes/                     # FastAPI routers (21 file .py, 13 routers đăng ký)
├── adapters/                   # LangChain adapter (HVHQRetriever — tùy chọn)
├── config/                     # intents.yaml, subsection_rules.yaml
├── prompts/                    # templates.yaml (9 YAML templates)
├── scripts/                    # benchmark_v7.py, start_v7_zero_torch.ps1, verify_v7_deploy.ps1, ...
├── static/                     # Web UI + libs offline (Chart.js, Marked.js, DOMPurify 3.5.1)
├── tests/                      # 287 file test_*.py + golden catalog 68 câu
├── docs/                       # Tài liệu kỹ thuật & triển khai
├── data/                       # Tài liệu gốc theo KB
├── index/                      # FAISS (.faiss) & BM25S (.bm25s/)
└── models/                     # model/ (GGUF), embedding/ (ONNX/ST), reranker/ (ONNX/ST)
```

---

## API Endpoints Chính

| Method | Endpoint | Auth | Mô tả |
|--------|----------|------|-------|
| POST | `/ask` | Public | RAG query (sync) |
| POST | `/ask/stream` | Public | RAG query (SSE streaming, có `RAGCache` + `_StreamingSanitizer`) |
| GET | `/kbs` | Public | Danh sách Knowledge Bases |
| GET | `/kbs/statistics` | Admin | Thống kê KB |
| GET | `/models` | Public | Danh sách `llm_models`, `embedding_models`, `reranker_models` (ẩn đường dẫn tuyệt đối) |
| POST | `/models/change` | Admin | Đổi model `llm` / `embedding` / `reranker` hoặc `llama-server` URL hợp lệ |
| POST | `/build-index` | Admin | Build/rebuild index `.faiss` + `.bm25s` |
| GET | `/api/v1/health/live` | Public | Liveness probe |
| GET | `/api/v1/health/ready` | Public | Readiness probe (`503` khi `llama-server`/model lỗi) |
| GET | `/api/v1/health` | Admin | Health check chi tiết |
| GET | `/api/v1/metrics` | Admin | Prometheus metrics |

Xem đầy đủ tại [docs/API_REFERENCE.md](docs/API_REFERENCE.md).

---

## Testing & Docker

```bash
# Kiểm thử trọng tâm V7.1 & deploy tools
pytest tests/test_v7_deploy_tools.py tests/test_module_size_limits.py tests/test_module_all_lists.py tests/test_config_values.py -q

# Docker (Zero-PyTorch image từ requirements-zero-torch.txt, port 8000, non-root appuser)
docker-compose up -d
# Với monitoring (yêu cầu đặt GF_SECURITY_ADMIN_PASSWORD trong .env)
docker-compose --profile monitoring up -d
```

---

## Lịch Sử Phiên Bản

| Version | Date | Highlights |
|---------|------|------------|
| **7.2.0** | 2026-12-28 | Sửa lỗi khiến `llama-server` không khởi động, đổi embedding mặc định, xếp hạng theo tiêu đề Điều, giữ công thức Word, bộ đánh giá holdout. Xem [docs/AUDIT_V7.2.md](docs/AUDIT_V7.2.md) |
| **7.1.0** | 2026-12-24 | Batch 4: runtime/lock fixes, **96.72% Article Hit / 0.8811 MRR** (68 câu), ONNX/CPU turbo, security/Dockerfile Zero-PyTorch, `verify_v7_deploy.ps1` & `DEPLOY_WINDOWS_8GB_V7.md` (PR #2) |
| **7.0.0** | 2026-12-23 | Batches 1–3: 8 GB RAM defaults, DOCX 0%-loss chunking, Zero-PyTorch ONNX INT8, BM25S mmap, `llama-server`, single query encode, Parent-Child & Adaptive Fast-Path |
| **2.5.8** | 2026-06-12 | Subsection rules YAML, sync `/ask` timing metrics, retry optimization |
| **2.5.7** | 2026-05-31 | Golden accuracy eval, contextual retrieval flags, CRAG-lite validator feedback |
| **2.5.6** | 2026-05-31 | Code review remediation (12-phase TDD), public read redaction |
| **2.5.3–2.5.5** | 2026-05 | Security hardening, router-level auth, Navy UI branding |

Xem [docs/CHANGELOG.md](docs/CHANGELOG.md) để biết chi tiết.

---

## License & Support

- **License:** Internal use — Khoa Kỹ thuật Cơ sở, Học viện Hải quân Việt Nam
- **Email:** [admin@hvhq.edu.vn]
- **Docs:** [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | [docs/DEPLOY_WINDOWS_8GB_V7.md](docs/DEPLOY_WINDOWS_8GB_V7.md)
