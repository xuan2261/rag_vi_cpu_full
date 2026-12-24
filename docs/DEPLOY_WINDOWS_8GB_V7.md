# Checklist Triển Khai Offline V7.1 Trên Máy Windows LAN 8 GB RAM (CPU-only)

Hướng dẫn triển khai trọn gói bản **V7.1** (đã merge vào `master` qua PR #2 — Zero-PyTorch ONNX INT8, `BM25S` mmap không pickle, `llama-server` sidecar, Contextual Indexing, Parent-Child & Adaptive Fast-Path) trên máy văn phòng **Windows 10/11, 8 GB RAM, chỉ dùng CPU, không có Internet**.

---

## 1. Chuẩn bị file & cấu trúc thư mục offline

Tải sẵn trên máy có Internet, copy sang máy đích qua USB / mạng LAN theo đúng cấu trúc:

```text
rag_vi_cpu_full\
├── bin\
│   └── llama-server.exe                         # llama.cpp Windows x64 CPU AVX2 (v1.2.0+)
├── models\
│   ├── model\
│   │   └── Qwen3.5-2B-Instruct-Q4_K_M.gguf      # Khuyến nghị cho 8 GB RAM (~1.3–1.6 GB)
│   │       # (Hoặc Qwen2.5-3B-Instruct-Q4_K_M.gguf nếu RAM trống rộng)
│   ├── embedding\
│   │   └── vietnamese-bi-encoder-onnx\
│   │       ├── model_quantized.onnx             # hoặc int8_accurate.onnx / onnx\model_int8.onnx
│   │       ├── tokenizer.json                   # BẮT BUỘC có để chạy không cần transformers
│   │       ├── config.json
│   │       └── 1_Pooling\config.json            # (nếu có)
│   └── reranker\
│       └── bge-reranker-v2-m3-onnx\
│           ├── model_quantized.onnx             # ONNX INT8 (~570 MB) hoặc AITeamVN/Vietnamese_Reranker INT8
│           └── tokenizer.json                   # BẮT BUỘC có
├── data\
│   ├── daotao\
│   │   └── QuyCheDaoTaoDaiHoc_HVHQ.docx
│   └── chucdanh\
│       └── TieuChuanChucDanhSQKT.docx
└── wheelhouse\                                  # Gói Python .whl để cài offline
```

> **Lưu ý kiểm tra `llama-server.exe`:** Dùng bản build hỗ trợ cờ `--no-chat-input-special`, `-ctk q8_0`, `-ctv q8_0`, `--cache-reuse 256` và `--no-mlock`.

---

## 2. Cài đặt môi trường Python Zero-PyTorch (không cần `torch` / `gcc`)

### Bước 2a — Trên máy có mạng (tạo `wheelhouse\`)
```powershell
pip download -r requirements-zero-torch.txt -d wheelhouse --python-version 311 --only-binary=:all:
```
*(Nếu dùng Python 3.12 trên máy đích thì đổi `--python-version 312` cho khớp.)*

### Bước 2b — Trên máy Windows LAN đích (cài hoàn toàn offline)
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip --no-index --find-links wheelhouse
.venv\Scripts\pip.exe install --no-index --find-links wheelhouse -r requirements-zero-torch.txt
```

### Kiểm chứng sạch PyTorch
```powershell
.venv\Scripts\python.exe -c "import onnxruntime, tokenizers, bm25s, faiss, nh3, httpx, docx, pypdf; import core.onnx_embedding, core.onnx_reranker, sys; assert 'torch' not in sys.modules; print('OK ZERO-TORCH')"
```

---

## 3. Cấu hình `.env` chuẩn V7.1 (8 GB RAM Standard)

Tạo token admin ngẫu nhiên trước:
```powershell
.venv\Scripts\python.exe scripts\generate-admin-token.py
```

Tạo file `.env` tại thư mục gốc dự án (không commit `.env` lên git):

```env
# --- Zero-PyTorch Backend ---
LLM_BACKEND=llama_server
LLAMA_SERVER_URL=http://127.0.0.1:8081
LLAMA_SERVER_ALLOWED_HOSTS=127.0.0.1,localhost,::1
LLM_MODEL_PROFILE=qwen3

EMBEDDING_BACKEND=onnx
EMB_MODEL=.\models\embedding\vietnamese-bi-encoder-onnx
RERANKER_BACKEND=onnx
RERANKER_PATH=.\models\reranker\bge-reranker-v2-m3-onnx
ONNX_QUANT_PREFERENCE=int8

# --- LLM Tuning (8 GB RAM Windows LAN) ---
CTX_LEN=4096
LLM_N_BATCH=512
LLM_USE_MMAP=true
LLM_USE_MLOCK=false
LLM_KV_CACHE_TYPE=q8_0

# --- V7.1 Retrieval & Accuracy ---
CONTEXTUAL_INDEXING_ENABLED=true
PARENT_CHILD_EXPANSION_ENABLED=true
ADAPTIVE_FAST_PATH_ENABLED=true
HYBRID_ALPHA=0.65
HYBRID_POOL=50
BM25_BOOST=1.0
RERANKER_MAX_CANDIDATES=10
MAX_CONTEXT_TOKENS=2048

# --- Security & LAN Privacy ---
ALLOW_LEGACY_BM25_PICKLE=0
RAG_LOG_REDACT_QUERIES=1
RAG_DEBUG_PERSIST=0
HVHQ_ADMIN_TOKEN=<dan_token_vua_tao>

# --- Network ---
HOST=0.0.0.0
PORT=8000
```

> **Chế độ Lite (máy 4–6 GB RAM):** thêm/đổi các dòng sau để hạ RAM đỉnh xuống ~3.8–4.5 GB:
> ```env
> CTX_LEN=2048
> PRELOAD_RERANKER=false
> RERANKER_BACKEND=auto
> ORT_DISABLE_MEM_ARENA=1
> ```

---

## 4. Rebuild Index `.bm25s` (không pickle, bật Contextual Indexing)

Vì V7.1 bật mặc định `CONTEXTUAL_INDEXING_ENABLED=true`, chuyển role/rank sang **title-scoped**, và khóa `ALLOW_LEGACY_BM25_PICKLE=0`, **bắt buộc rebuild lại index** khi nâng cấp từ bản cũ:

```powershell
# Khuyến nghị: chạy script verify_v7_deploy.ps1 (tự rebuild cả daotao & chucdanh, không mở server)
.\scripts\verify_v7_deploy.ps1 `
  -LlamaServerExe ".\bin\llama-server.exe" `
  -GgufModel ".\models\model\Qwen3.5-2B-Instruct-Q4_K_M.gguf" `
  -EmbModelDir ".\models\embedding\vietnamese-bi-encoder-onnx" `
  -RerankerModelDir ".\models\reranker\bge-reranker-v2-m3-onnx"
```

Hoặc rebuild thủ công từng KB (chỉ gọi `build_index_for_kb`, thoát ngay sau khi xong):
```powershell
.venv\Scripts\python.exe -c "from index_and_run import build_index_for_kb; print('daotao:', build_index_for_kb('daotao')); print('chucdanh:', build_index_for_kb('chucdanh'))"
```

Kiểm chứng đầu ra sau rebuild:
- Tồn tại `index\daotao\bm25.bm25s\meta.json` và `index\chucdanh\bm25.bm25s\meta.json` (chỉ chứa `.npy`/`.json`, **0 file `.pkl` mới**).
- Sau khi xác nhận chạy ổn định, có thể xóa file `bm25.pkl` cũ nếu còn sót lại.

---

## 5. Khởi chạy Production & Chạy Kiểm Tra Live + Benchmark 68 câu

### Bước 5a — Chạy kiểm tra đầy đủ trước khi mở LAN (bao gồm `benchmark_v7.py --mode full`)
```powershell
.\scripts\verify_v7_deploy.ps1 `
  -LlamaServerExe ".\bin\llama-server.exe" `
  -GgufModel ".\models\model\Qwen3.5-2B-Instruct-Q4_K_M.gguf" `
  -EmbModelDir ".\models\embedding\vietnamese-bi-encoder-onnx" `
  -RerankerModelDir ".\models\reranker\bge-reranker-v2-m3-onnx"
```
*(Nếu chỉ muốn chạy riêng benchmark 68 câu sau này:)*
```powershell
.venv\Scripts\python.exe scripts\benchmark_v7.py --mode full `
  --catalog tests\_golden\rag_accuracy\catalog_v7_extended.json `
  --profiles hybrid_rerank,hybrid_fast_path,parent_child_fast_path `
  --output-dir plans\reports
```

### Bước 5b — Khởi chạy hệ thống chính thức (`llama-server.exe` + FastAPI)
```powershell
.\scripts\start_v7_zero_torch.ps1 `
  -LlamaServerExe ".\bin\llama-server.exe" `
  -GgufModel ".\models\model\Qwen3.5-2B-Instruct-Q4_K_M.gguf" `
  -EmbModelDir ".\models\embedding\vietnamese-bi-encoder-onnx" `
  -RerankerModelDir ".\models\reranker\bge-reranker-v2-m3-onnx"
```
*(Script tự detect số nhân vật lý, xuất `LLM_MODEL_PROFILE`, `ORT_NUM_THREADS`, chờ `/health` HTTP 200, và tự tắt `llama-server.exe` khi bạn bấm `Ctrl+C`.)*

### Bước 5c — Kiểm tra endpoint live từ cửa sổ PowerShell thứ 2
```powershell
.\scripts\verify_v7_deploy.ps1 -SkipRebuild -SkipBenchmark -CheckLive -AdminToken "<token>"
```

---

## 6. Bảng Tiêu Chí Nghiệm Thu (Go / No-Go) & Xử Lý Sự Cố

### Tiêu chí nghiệm thu trên máy Windows LAN 8 GB RAM
| Hạng mục | Ngưỡng đạt | Cách kiểm tra |
|---|---|---|
| Không phụ thuộc PyTorch | `0` import `torch` | `verify_v7_deploy.ps1` mục 2 |
| Index không pickle | Tồn tại `bm25.bm25s\meta.json` | `verify_v7_deploy.ps1` mục 4 |
| `Article Hit` (68 câu `--mode full`) | `>= 0.94` | `plans\reports\v7-benchmark-*.md` |
| `MRR` (68 câu `--mode full`) | `>= 0.85` | `plans\reports\v7-benchmark-*.md` |
| `Must Contain` (68 câu `--mode full`) | `>= 0.88` | `plans\reports\v7-benchmark-*.md` |
| `Not Found Pass` (7 câu âm tính) | `1.0000` | `plans\reports\v7-benchmark-*.md` |
| Lỗi runtime (`errors`) | `0` | `plans\reports\v7-benchmark-*.md` |
| Tổng RAM đỉnh cả máy (OS + RAG) | `< 6.2 GB` (dư `>= 1.8 GB`) | Task Manager / `RSS Peak` |
| Readiness & Security Headers | `/api/v1/health/ready` = `200`, có `X-Content-Type-Options: nosniff` | `verify_v7_deploy.ps1 -CheckLive` |

### Xử lý sự cố nhanh
- **`tokenizer.json not found for ONNX model`**: copy đủ `tokenizer.json` (và `tokenizer_config.json`, `config.json`) từ cùng repo model vào thư mục gốc của model hoặc thư mục con `onnx\`.
- **`WinError 32` khi rebuild index `.bm25s` đang chạy server**: dừng `start_v7_zero_torch.ps1` trước khi rebuild, hoặc gọi `build_index_for_kb` từ tiến trình riêng khi server đã tắt.
- **`/api/v1/health/ready` trả `503`**: kiểm tra `llama-server.exe` còn chạy ở `http://127.0.0.1:8081/health` và thư mục `models\embedding\...` tồn tại.
- **`llama-server` báo cờ không hợp lệ**: cập nhật bản build `llama.cpp` Windows x64 mới hơn (hỗ trợ `--no-chat-input-special`, `-ctk`, `-ctv`, `--cache-reuse`).
- **Tường lửa Windows chặn máy khác trong LAN**: mở Inbound TCP port `8000` (chỉ Private/Domain network); **không** mở port `8081` ra LAN (`llama-server` chỉ bind `127.0.0.1`).
