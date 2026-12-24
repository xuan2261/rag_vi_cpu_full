# Hướng Dẫn Cài Đặt - HVHQ RAG Assistant

Hướng dẫn cài đặt, cấu hình và triển khai hệ thống RAG tiếng Việt (Zero-PyTorch ONNX INT8 + `BM25S` + `llama-server`).

**Phiên bản:** V7.1 | **Cập nhật:** 2026-12-24

> Triển khai offline trên máy văn phòng **Windows 10/11 LAN 8 GB RAM (không Internet)**: xem checklist trọn gói tại [DEPLOY_WINDOWS_8GB_V7.md](./DEPLOY_WINDOWS_8GB_V7.md).

---

## Mục Lục

1. [Yêu Cầu Hệ Thống](#1-yêu-cầu-hệ-thống)
2. [Cài Đặt Môi Trường](#2-cài-đặt-môi-trường)
3. [Cấu Hình](#3-cấu-hình)
4. [Cài Đặt Models](#4-cài-đặt-models)
5. [Chạy Ứng Dụng](#5-chạy-ứng-dụng)
6. [Triển Khai Docker](#6-triển-khai-docker)
7. [Xác Minh Cài Đặt](#7-xác-minh-cài-đặt)

---

## 1. Yêu Cầu Hệ Thống

### 1.1 Phần Cứng

| Thành phần | Chế độ Lite (4–6 GB) | Standard (8 GB — khuyến nghị) | Máy chủ mở rộng |
|------------|----------------------|-------------------------------|-----------------|
| **CPU** | 4 cores (AVX2) | 4+ cores (AVX2) | 8+ cores |
| **RAM** | 4–6 GB (~3.8–4.5 GB đỉnh) | **8 GB (~5.4 GB đỉnh)** | 16+ GB |
| **Disk** | 10 GB | 15–20 GB | 50+ GB |
| **GPU** | Không cần | Không cần | Tùy chọn |

### 1.2 Hệ Điều Hành

- Windows 10/11 (64-bit) — mục tiêu LAN chính
- Ubuntu 20.04 / 22.04 / 24.04 LTS
- macOS 12+ (Intel / Apple Silicon)

### 1.3 Phần Mềm

| Software | Phiên bản |
|----------|-----------|
| Python | **3.11 – 3.12** |
| pip | 22.0+ |
| `llama-server.exe` | Bản build `llama.cpp` Windows x64 CPU AVX2 hỗ trợ `--no-chat-input-special`, `-ctk/-ctv q8_0`, `--cache-reuse 256`, `--no-mlock` |
| Docker (tùy chọn) | 20.10+ |

---

## 2. Cài Đặt Môi Trường

### 2.1 Clone Repository

```bash
git clone https://github.com/xuan2261/rag_vi_cpu_full.git
cd rag_vi_cpu_full
```

### 2.2 Tạo Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux/macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2.3 Cài Đặt Dependencies

**Khuyến nghị — Zero-PyTorch (`requirements-zero-torch.txt`, 17 gói, không cần `torch`/`gcc`):**

```bash
pip install --upgrade pip
pip install -r requirements-zero-torch.txt
```

*(Triển khai offline không Internet: tạo `wheelhouse\` trên máy có mạng bằng `pip download -r requirements-zero-torch.txt -d wheelhouse --only-binary=:all:` rồi cài bằng `--no-index --find-links wheelhouse`. Chi tiết: [DEPLOY_WINDOWS_8GB_V7.md](./DEPLOY_WINDOWS_8GB_V7.md).)*

**Legacy (chỉ dùng khi cần PyTorch / `sentence-transformers` / `llama-cpp-python` in-process):**

```bash
pip install -r requirements.txt
```

### 2.4 Kiểm Tra Sạch PyTorch

```bash
python -c "import onnxruntime, tokenizers, bm25s, faiss, nh3, httpx, docx, pypdf; import core.onnx_embedding, core.onnx_reranker, sys; assert 'torch' not in sys.modules; print('OK ZERO-TORCH')"
```

---

## 3. Cấu Hình

### 3.1 Tạo File `.env`

```bash
cp .env.example .env
```

Cấu hình mẫu V7.1 (tối ưu cho **8 GB RAM CPU LAN**):

```env
# --- Zero-PyTorch Backend ---
LLM_BACKEND=llama_server
LLAMA_SERVER_URL=http://127.0.0.1:8081
LLAMA_SERVER_ALLOWED_HOSTS=127.0.0.1,localhost,::1
LLM_MODEL_PROFILE=qwen3

EMBEDDING_BACKEND=onnx
EMB_MODEL=./models/embedding/vietnamese-bi-encoder-onnx
RERANKER_BACKEND=onnx
RERANKER_PATH=./models/reranker/bge-reranker-v2-m3-onnx
ONNX_QUANT_PREFERENCE=int8

# --- LLM Tuning (8 GB RAM) ---
CTX_LEN=4096
LLM_N_BATCH=512
LLM_USE_MMAP=true
LLM_USE_MLOCK=false
LLM_KV_CACHE_TYPE=q8_0
MAX_TOKENS=1500
TEMPERATURE=0.1

# --- V7.1 Retrieval & Accuracy ---
CONTEXTUAL_INDEXING_ENABLED=true
PARENT_CHILD_EXPANSION_ENABLED=true
ADAPTIVE_FAST_PATH_ENABLED=true
HYBRID_ALPHA=0.65
BM25_BOOST=1.0
HYBRID_POOL=50
RERANKER_MAX_CANDIDATES=10
MAX_CONTEXT_TOKENS=2048

# --- Security & Server ---
ALLOW_LEGACY_BM25_PICKLE=0
RAG_LOG_REDACT_QUERIES=1
RAG_DEBUG_PERSIST=0
HVHQ_ADMIN_TOKEN=<token_sinh_tu_script>
HOST=0.0.0.0
PORT=8000
```

> **Chế độ Lite (4–6 GB RAM):** đặt thêm `CTX_LEN=2048`, `PRELOAD_RERANKER=false`, `ORT_DISABLE_MEM_ARENA=1`.

### 3.2 Lưu Ý Về Biến Môi Trường

- `DATA_DIR`, `INDEX_DIR`, `STATIC_DIR`, `MODELS_DIR` **được đọc từ env** trong `core/config_values.py` (mặc định `./data`, `./index`, `./static`, `./models`).
- `CHUNK_OVERLAP` và `TOP_K` (không hậu tố `_DEFAULT`) không phải env vars của `RAGConfig`; dùng `TOP_K_DEFAULT` thay cho `TOP_K`.
- Xem đầy đủ mặc định và ý nghĩa tại [config-parameters-reference.md](./config-parameters-reference.md).

### 3.3 Hardening Production (LAN HVHQ)

**Bearer Auth (backend):**

```bash
python scripts/generate-admin-token.py >> .env
# Tối thiểu 32 ký tự; để trống sẽ vô hiệu hóa admin endpoints (chỉ-đọc).
```

Các endpoint quản trị/mutation (`/upload`, `/models/change`, `/kbs/*` trừ `GET /kbs`, `/debug/*`, `/embedding/*`, `/migration/*`, `/config/*`, `/logging/*`, `/system/*`, `/api/v1/health`, `/api/v1/metrics`) yêu cầu header `Authorization: Bearer <token>`.

> **Lưu ý đang hoãn:** phần nhập/gửi Bearer Token trên giao diện web (`static/*.html`) tạm hoãn sang đợt sau; các thao tác quản trị hiện gọi qua CLI/API client có header `Authorization: Bearer <token>`.

**Các lớp bảo vệ mặc định V7.1:**
- `ALLOW_LEGACY_BM25_PICKLE=0` — fail-closed, chỉ đọc chỉ mục `.bm25s` không pickle.
- `LLAMA_SERVER_ALLOWED_HOSTS=127.0.0.1,localhost,::1` — chặn SSRF khi cấu hình URL `llama-server`.
- `HVHQ_CORS_ORIGINS` — mặc định deny-by-default (đặt danh sách origin cụ thể khi cần, không dùng `*`).
- `HVHQ_ENABLE_API_DOCS=0` — ẩn `/docs`, `/redoc`, `/openapi.json` trên production.
- Security headers tự động: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- `RAG_LOG_REDACT_QUERIES=1` và `RAG_DEBUG_PERSIST=0` để tránh lộ truy vấn người dùng qua log/disk.
- `ENABLE_EXPERIMENTAL_LEGAL_GRAPH=0` — giữ tắt mặc định vì module thử nghiệm dùng `pickle.load`.

**Smoke check bảo mật:**

```bash
curl -X POST http://localhost:8000/models/change        # → 401
curl http://localhost:8000/api/v1/health                # → 401
curl http://localhost:8000/debug-files/anything         # → 404
curl -H "Authorization: Bearer $HVHQ_ADMIN_TOKEN" http://localhost:8000/system/status
```

---

## 4. Cài Đặt Models

### 4.1 Cấu Trúc Thư Mục Chuẩn

```text
rag_vi_cpu_full/
├── bin/
│   └── llama-server.exe                    # llama.cpp sidecar (Windows x64 AVX2)
└── models/
    ├── model/
    │   └── Qwen3.5-2B-Instruct-Q4_K_M.gguf # Khuyến nghị 8 GB RAM (~1.3–1.6 GB)
    ├── embedding/
    │   └── vietnamese-bi-encoder-onnx/
    │       ├── model_quantized.onnx        # hoặc int8_accurate.onnx / onnx/model_int8.onnx
    │       ├── tokenizer.json              # BẮT BUỘC cho Zero-PyTorch
    │       └── config.json
    └── reranker/
        └── bge-reranker-v2-m3-onnx/
            ├── model_quantized.onnx        # ONNX INT8 (~570 MB)
            └── tokenizer.json              # BẮT BUỘC cho Zero-PyTorch
```

> **Lưu ý đường dẫn:** `RERANKER_PATH` trong `core/config_values.py` mặc định trỏ tới `models/reranker/bge-reranker-v2-m3` (bên trong `models/reranker/`). Nếu dùng model ONNX INT8, trỏ `EMB_MODEL` và `RERANKER_PATH` đến đúng thư mục chứa `model_quantized.onnx` + `tokenizer.json`.

### 4.2 LLM Khuyến Nghị Cho CPU 8 GB RAM

| Model | Dung lượng Q4_K_M | Ghi chú |
|-------|-------------------|---------|
| `Qwen3.5-2B-Instruct-Q4_K_M.gguf` | ~1.3–1.6 GB | **Khuyến nghị số 1** cho 8 GB RAM (profile `qwen3`, `temperature=0.2`, `strip_thinking=true`) |
| `Qwen2.5-3B-Instruct-Q4_K_M.gguf` | ~2.0 GB | Mặc định legacy `GGUF_PATH` nếu RAM trống rộng |
| `gemma-4-E2B-it-Q4_K_M.gguf` | ~2.9 GB | Tốt cho văn bản pháp lý, cần máy RAM dư rộng |

---

## 5. Chạy Ứng Dụng

### 5.1 Rebuild Index `.bm25s` (bắt buộc khi nâng cấp từ bản cũ)

V7.1 bật mặc định `CONTEXTUAL_INDEXING_ENABLED=true`, chuyển role/rank sang title-scoped và khóa `ALLOW_LEGACY_BM25_PICKLE=0`. Hãy rebuild lại chỉ mục để sinh `index/<kb>/bm25.bm25s/meta.json` (không `.pkl`):

```bash
python index_and_run.py --build-index --kb default
# Hoặc trên Windows (kiểm tra trọn gói + rebuild + benchmark):
# .\scripts\verify_v7_deploy.ps1 ...
```

### 5.2 Khởi Chạy Windows Production (Zero-PyTorch + `llama-server`)

```powershell
.\scripts\start_v7_zero_torch.ps1 `
  -LlamaServerExe ".\bin\llama-server.exe" `
  -GgufModel ".\models\model\Qwen3.5-2B-Instruct-Q4_K_M.gguf" `
  -EmbModelDir ".\models\embedding\vietnamese-bi-encoder-onnx" `
  -RerankerModelDir ".\models\reranker\bge-reranker-v2-m3-onnx"
```

Script tự phát hiện số nhân vật lý, xuất `LLM_MODEL_PROFILE`, `ORT_NUM_THREADS`, chờ `/health` của `llama-server`, chạy FastAPI ở port `8000` và tự dọn tiến trình con khi nhấn `Ctrl+C`.

### 5.3 Khởi Chạy Trực Tiếp (Dev / Linux)

```bash
python index_and_run.py
# Mở http://localhost:8000
```

> **Guardrail tiến trình đơn:** Mặc định hệ thống kiểm tra `WEB_CONCURRENCY <= 1` (`assert_supported_worker_count` trong `index_and_run.py`) để bảo vệ SSE concurrency counter và bộ nhớ phiên. Chỉ dùng multi-worker sau khi hoàn tất migration SQLite (`scripts/migrate_to_shared_store.py`) và cấu hình `WORKER_INDEX`.

---

## 6. Triển Khai Docker (Zero-PyTorch)

`Dockerfile` đã chuyển sang multi-stage `python:3.11-slim` cài từ `requirements-zero-torch.txt` (chỉ thêm runtime `libgomp1`, chạy bằng non-root `appuser`, cổng `8000`).

```bash
# Build & chạy ứng dụng chính
docker-compose up -d --build

# Chạy kèm Prometheus + Grafana (bắt buộc đặt GF_SECURITY_ADMIN_PASSWORD trong .env)
docker-compose --profile monitoring up -d

# Xem logs / dừng
docker-compose logs -f rag-app
docker-compose down
```

---

## 7. Xác Minh Cài Đặt

### 7.1 Kiểm Tra Health Probes

```bash
# Public probes
curl http://localhost:8000/api/v1/health/live
curl http://localhost:8000/api/v1/health/ready   # trả 503 nếu llama-server/model lỗi

# Admin health check chi tiết
curl -H "Authorization: Bearer $HVHQ_ADMIN_TOKEN" http://localhost:8000/api/v1/health
```

### 7.2 Kiểm Tra Benchmark & Deploy Tools

```bash
# Benchmark offline 68 câu (BM25S + Parent-Child + Fast-Path)
python scripts/benchmark_v7.py --mode offline-bm25s --no-write

# Benchmark full trên máy đích (cần ONNX + llama-server)
python scripts/benchmark_v7.py --mode full --catalog tests/_golden/rag_accuracy/catalog_v7_extended.json

# Test trọng tâm
pytest tests/test_v7_deploy_tools.py tests/test_module_size_limits.py tests/test_module_all_lists.py tests/test_config_values.py -q
```

Trên Windows có thể chạy trọn gói kiểm tra live:

```powershell
.\scripts\verify_v7_deploy.ps1 -SkipRebuild -SkipBenchmark -CheckLive -AdminToken "<token>"
```

---

## Tài Liệu Liên Quan

- [DEPLOY_WINDOWS_8GB_V7.md](./DEPLOY_WINDOWS_8GB_V7.md) — Checklist offline Windows LAN 8 GB RAM & tiêu chí Go/No-Go
- [config-parameters-reference.md](./config-parameters-reference.md) — Toàn bộ tham số cấu hình V7.1
- [INSTALLATION-advanced.md](./INSTALLATION-advanced.md) — Cấu hình nâng cao, monitoring Prometheus/Grafana