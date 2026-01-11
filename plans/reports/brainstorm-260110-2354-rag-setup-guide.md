# Hướng Dẫn Chi Tiết: Cấu Hình và Chạy RAG Vietnamese System

> **Mục tiêu:** Hướng dẫn step-by-step từ đầu đến cuối cho người dùng Intermediate
> **Phạm vi:** Development (local) + Production (server), CPU + GPU
> **Ngày tạo:** 2026-01-10

---

## Mục Lục

1. [Tổng Quan Hệ Thống](#1-tổng-quan-hệ-thống)
2. [Yêu Cầu Hệ Thống](#2-yêu-cầu-hệ-thống)
3. [Cài Đặt Môi Trường](#3-cài-đặt-môi-trường)
4. [Tải và Cấu Hình Models](#4-tải-và-cấu-hình-models)
5. [Cấu Hình Environment Variables](#5-cấu-hình-environment-variables)
6. [Chuẩn Bị Knowledge Base](#6-chuẩn-bị-knowledge-base)
7. [Build Index và Chạy Server](#7-build-index-và-chạy-server)
8. [Triển Khai Production](#8-triển-khai-production)
9. [Docker Deployment](#9-docker-deployment)
10. [Troubleshooting](#10-troubleshooting)
11. [Performance Tuning](#11-performance-tuning)

---

## 1. Tổng Quan Hệ Thống

### 1.1 Kiến Trúc RAG Pipeline

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────┐
│   User      │────▶│  FastAPI Server  │────▶│  Response   │
│   Query     │     │  (index_and_run) │     │  (Stream)   │
└─────────────┘     └────────┬─────────┘     └─────────────┘
                             │
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
       ┌───────────┐  ┌───────────┐  ┌───────────┐
       │   FAISS   │  │   BM25    │  │  Reranker │
       │ (Semantic)│  │ (Keyword) │  │  (BGE v2) │
       └───────────┘  └───────────┘  └───────────┘
              │              │              │
              └──────────────┼──────────────┘
                             ▼
                    ┌─────────────────┐
                    │   LLM (GGUF)    │
                    │ Qwen/Vistral/...│
                    └─────────────────┘
```

### 1.2 Thành Phần Chính

| Component | Mô tả | File/Module |
|-----------|-------|-------------|
| **Entry Point** | FastAPI server chính | `index_and_run.py` |
| **Config** | Singleton configuration | `core/config_values.py` |
| **Search** | Hybrid search (FAISS + BM25) | `core/search.py` |
| **Routes** | API endpoints | `routes/*.py` |
| **Frontend** | Web UI | `static/index.html` |

---

## 2. Yêu Cầu Hệ Thống

### 2.1 Hardware - CPU Only

| Thành phần | Tối thiểu | Khuyến nghị |
|------------|-----------|-------------|
| **CPU** | 4 cores | 8+ cores (Intel i5/Ryzen 5+) |
| **RAM** | 16 GB | 32 GB |
| **Disk** | 20 GB SSD | 50+ GB NVMe SSD |
| **OS** | Windows 10/Ubuntu 20.04 | Windows 11/Ubuntu 22.04 |

### 2.2 Hardware - GPU (Optional, tăng tốc đáng kể)

| Thành phần | Tối thiểu | Khuyến nghị |
|------------|-----------|-------------|
| **GPU** | NVIDIA GTX 1060 6GB | RTX 3060 12GB+ |
| **VRAM** | 6 GB | 8+ GB |
| **CUDA** | 11.7+ | 12.0+ |
| **cuDNN** | 8.6+ | 8.9+ |

### 2.3 Software Requirements

```
Python          3.10 - 3.11 (QUAN TRỌNG: không dùng 3.12+)
pip             22.0+
Git             2.30+
Git LFS         3.0+ (để tải models từ HuggingFace)
Docker          20.10+ (optional)
CUDA Toolkit    11.7+ (nếu dùng GPU)
```

---

## 3. Cài Đặt Môi Trường

### 3.1 Clone Repository

```bash
# Clone project
git clone <repository-url>
cd rag_vi_cpu_full
```

### 3.2 Tạo Virtual Environment

**Windows (PowerShell - Recommended):**
```powershell
# Tạo venv
python -m venv .venv

# Kích hoạt
.\.venv\Scripts\Activate.ps1

# Nếu bị lỗi ExecutionPolicy:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**Windows (CMD):**
```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

**Linux/macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3.3 Cài Đặt Dependencies

#### 3.3.1 CPU Only (Mặc định)

```bash
# Upgrade pip
pip install --upgrade pip

# Cài đặt tất cả dependencies
pip install -r requirements.txt
```

#### 3.3.2 Với GPU (NVIDIA CUDA)

```bash
# Bước 1: Cài đặt dependencies cơ bản
pip install --upgrade pip
pip install -r requirements.txt

# Bước 2: Cài đặt lại llama-cpp-python với CUDA support
pip uninstall llama-cpp-python -y

# Windows với CUDA 12.x
set CMAKE_ARGS=-DGGML_CUDA=on
pip install llama-cpp-python --no-cache-dir

# Linux với CUDA 12.x
CMAKE_ARGS="-DGGML_CUDA=on" pip install llama-cpp-python --no-cache-dir

# Bước 3: (Optional) Cài faiss-gpu thay faiss-cpu
pip uninstall faiss-cpu -y
pip install faiss-gpu
```

### 3.4 Verify Installation

```bash
# Kiểm tra các package quan trọng
python -c "import fastapi; print(f'FastAPI: {fastapi.__version__}')"
python -c "import llama_cpp; print('llama-cpp-python: OK')"
python -c "import faiss; print(f'FAISS: {faiss.__version__}')"
python -c "from sentence_transformers import SentenceTransformer; print('SentenceTransformers: OK')"

# Kiểm tra CUDA (nếu dùng GPU)
python -c "from llama_cpp import Llama; print('CUDA support:', hasattr(Llama, 'n_gpu_layers'))"
```

---

## 4. Tải và Cấu Hình Models

### 4.1 Cấu Trúc Thư Mục Models

```
models/
├── model/                    # LLM models (GGUF format)
│   └── qwen2.5-3b-instruct.Q4_K_M.gguf
├── embedding/                # Embedding models
│   └── vietnamese-bi-encoder/
│       ├── config.json
│       ├── model.safetensors
│       └── tokenizer.json
└── bge-reranker-v2-m3/       # Reranker model
    ├── config.json
    └── model.safetensors
```

### 4.2 Tải LLM Model (GGUF)

#### Option A: Dùng wget/curl

```bash
# Tạo thư mục
mkdir -p models/model

# Tải Qwen 2.5 3B (khuyến nghị cho tiếng Việt, ~2GB)
wget -O models/model/qwen2.5-3b-instruct.Q4_K_M.gguf \
  "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf"
```

#### Option B: Dùng huggingface-cli

```bash
pip install huggingface-hub

# Tải Qwen 2.5 3B
huggingface-cli download Qwen/Qwen2.5-3B-Instruct-GGUF \
  qwen2.5-3b-instruct-q4_k_m.gguf \
  --local-dir models/model
```

#### Bảng So Sánh LLM Models

| Model | Size | RAM/VRAM | Tiếng Việt | Speed |
|-------|------|----------|------------|-------|
| **Qwen 2.5 3B Q4** | 2 GB | 4 GB | ★★★★☆ | Nhanh |
| Vistral 7B Q4 | 4 GB | 6 GB | ★★★★★ | Trung bình |
| Llama 3.1 8B Q4 | 5 GB | 8 GB | ★★★☆☆ | Chậm |
| Gemma 2 9B Q4 | 5 GB | 8 GB | ★★★★☆ | Chậm |

### 4.3 Tải Embedding Model

```bash
# Tạo thư mục
mkdir -p models/embedding

# Cài Git LFS (nếu chưa có)
git lfs install

# Clone vietnamese-bi-encoder (khuyến nghị cho tiếng Việt)
git clone https://huggingface.co/bkai-foundation-models/vietnamese-bi-encoder \
  models/embedding/vietnamese-bi-encoder
```

**Hoặc dùng Python:**
```python
from sentence_transformers import SentenceTransformer

# Tải và lưu
model = SentenceTransformer('bkai-foundation-models/vietnamese-bi-encoder')
model.save('models/embedding/vietnamese-bi-encoder')
```

### 4.4 Tải Reranker Model

```bash
# Clone BGE Reranker v2 M3
git clone https://huggingface.co/BAAI/bge-reranker-v2-m3 \
  models/bge-reranker-v2-m3
```

---

## 5. Cấu Hình Environment Variables

### 5.1 Tạo File .env

Tạo file `.env` tại root directory:

```bash
# Windows
copy NUL .env

# Linux/macOS
touch .env
```

### 5.2 Cấu Hình CPU Only

```env
# ============================================
# HVHQ RAG Assistant - CPU Configuration
# ============================================

# --- Model Paths ---
GGUF_PATH=./models/model/qwen2.5-3b-instruct.Q4_K_M.gguf
EMB_MODEL=./models/embedding/vietnamese-bi-encoder
RERANKER_PATH=./models/bge-reranker-v2-m3

# --- LLM Configuration ---
CTX_LEN=8192
N_GPU_LAYERS=0
N_THREADS=4

# --- Hybrid Search ---
HYBRID_ALPHA=0.9
BM25_BOOST=0.7
HYBRID_POOL=60
TOP_K_DEFAULT=5

# --- Processing ---
CHUNK_SIZE=1200
STRICT_MODE=false

# --- Server ---
HOST=0.0.0.0
PORT=8686
```

### 5.3 Cấu Hình Với GPU

```env
# ============================================
# HVHQ RAG Assistant - GPU Configuration
# ============================================

# --- Model Paths ---
GGUF_PATH=./models/model/qwen2.5-3b-instruct.Q4_K_M.gguf
EMB_MODEL=./models/embedding/vietnamese-bi-encoder
RERANKER_PATH=./models/bge-reranker-v2-m3

# --- LLM Configuration ---
CTX_LEN=16384
N_GPU_LAYERS=99
N_THREADS=4

# --- Hybrid Search ---
HYBRID_ALPHA=0.9
BM25_BOOST=0.7
HYBRID_POOL=60
TOP_K_DEFAULT=5

# --- Processing ---
CHUNK_SIZE=1200
STRICT_MODE=false

# --- Server ---
HOST=0.0.0.0
PORT=8686
```

### 5.4 Giải Thích Các Biến Quan Trọng

| Biến | Mô tả | Giá trị |
|------|-------|---------|
| `N_GPU_LAYERS` | Số layers offload lên GPU (0=CPU only, 99=all) | 0-99 |
| `CTX_LEN` | Context window size | 4096-32768 |
| `N_THREADS` | Số CPU threads cho inference | 1-16 |
| `HYBRID_ALPHA` | Trọng số FAISS vs BM25 (1=100% FAISS) | 0.0-1.0 |
| `TOP_K_DEFAULT` | Số kết quả search trả về | 3-10 |
| `CHUNK_SIZE` | Kích thước chunk khi index | 400-1500 |

---

## 6. Chuẩn Bị Knowledge Base

### 6.1 Cấu Trúc Thư Mục Data

```
data/
├── default/              # KB mặc định
│   ├── document1.pdf
│   ├── document2.docx
│   └── document3.txt
├── quy_che/              # KB "quy_che"
│   └── quy_che_dao_tao.pdf
└── huong_dan/            # KB "huong_dan"
    └── so_tay_sinh_vien.pdf
```

### 6.2 Tạo Knowledge Base

```bash
# Tạo thư mục cho KB mặc định
mkdir -p data/default

# Copy tài liệu vào
cp /path/to/your/documents/*.pdf data/default/
cp /path/to/your/documents/*.docx data/default/

# Tạo thêm KB khác (optional)
mkdir -p data/quy_che
cp /path/to/quy_che/*.pdf data/quy_che/
```

### 6.3 Định Dạng File Hỗ Trợ

| Format | Extension | Lưu ý |
|--------|-----------|-------|
| PDF | `.pdf` | Hỗ trợ text extraction |
| Word | `.docx` | MS Word 2007+ |
| Text | `.txt` | UTF-8 encoding |
| Markdown | `.md` | Plain text |

---

## 7. Build Index và Chạy Server

### 7.1 Build Index

```bash
# Build index cho KB mặc định
python index_and_run.py --build-index --kb default

# Build cho KB cụ thể
python index_and_run.py --build-index --kb quy_che

# Build tất cả KBs
python index_and_run.py --build-index
```

**Output mong đợi:**
```
[INFO] Loading documents from data/default...
[INFO] Found 15 documents
[INFO] Splitting into chunks (size=1200)...
[INFO] Created 234 chunks
[INFO] Building FAISS index...
[INFO] Building BM25 index...
[INFO] Index saved to index/default/
[INFO] Build complete in 45.2s
```

### 7.2 Chạy Server - Development

```bash
# Cách 1: Chạy trực tiếp
python index_and_run.py

# Cách 2: Với uvicorn (hot reload)
uvicorn index_and_run:app --reload --host 0.0.0.0 --port 8686
```

### 7.3 Chạy Server - Production

```bash
# Với multiple workers
uvicorn index_and_run:app --host 0.0.0.0 --port 8686 --workers 4

# Với gunicorn (Linux only)
gunicorn index_and_run:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8686
```

### 7.4 Truy Cập Ứng Dụng

Mở trình duyệt:
```
http://localhost:8686
```

**Các URL quan trọng:**

| URL | Mô tả |
|-----|-------|
| `http://localhost:8686` | Web UI chính |
| `http://localhost:8686/docs` | Swagger API docs |
| `http://localhost:8686/api/v1/health` | Health check |
| `http://localhost:8686/analytics.html` | Analytics dashboard |

### 7.5 Verify Server

```bash
# Health check
curl http://localhost:8686/api/v1/health

# Test query
curl -X POST http://localhost:8686/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Xin chào", "kb": "default"}'
```

---

## 8. Triển Khai Production

### 8.1 Systemd Service (Linux)

Tạo file `/etc/systemd/system/rag-app.service`:

```ini
[Unit]
Description=RAG Vietnamese Assistant
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/opt/rag_vi_cpu_full
Environment="PATH=/opt/rag_vi_cpu_full/.venv/bin"
ExecStart=/opt/rag_vi_cpu_full/.venv/bin/uvicorn index_and_run:app --host 0.0.0.0 --port 8686 --workers 4
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

**Kích hoạt service:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable rag-app
sudo systemctl start rag-app
sudo systemctl status rag-app
```

### 8.2 Windows Service (NSSM)

```powershell
# Tải NSSM từ https://nssm.cc/
# Cài đặt service
nssm install RAGApp "D:\rag_vi_cpu_full\.venv\Scripts\python.exe" "index_and_run.py"
nssm set RAGApp AppDirectory "D:\rag_vi_cpu_full"
nssm start RAGApp
```

### 8.3 Nginx Reverse Proxy

```nginx
server {
    listen 80;
    server_name rag.example.com;

    location / {
        proxy_pass http://127.0.0.1:8686;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 300s;
    }

    location /static/ {
        proxy_pass http://127.0.0.1:8686/static/;
        expires 1d;
        add_header Cache-Control "public, immutable";
    }
}
```

---

## 9. Docker Deployment

### 9.1 Build Docker Image

```bash
docker build -t rag-vi:latest .
```

### 9.2 Chạy Container

```bash
docker run -d \
  --name rag-app \
  -p 8686:8000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/index:/app/index \
  -v $(pwd)/models:/app/models \
  rag-vi:latest
```

### 9.3 Docker Compose

```bash
# Chỉ app
docker-compose up -d

# Với monitoring (Prometheus + Grafana)
docker-compose --profile monitoring up -d

# Xem logs
docker-compose logs -f rag-app

# Dừng
docker-compose down
```

### 9.4 Docker với GPU

```bash
# Chạy với NVIDIA GPU
docker run -d \
  --name rag-app-gpu \
  --gpus all \
  -p 8686:8000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/index:/app/index \
  -v $(pwd)/models:/app/models \
  -e N_GPU_LAYERS=99 \
  rag-vi:latest
```

---

## 10. Troubleshooting

### 10.1 Lỗi Thường Gặp

#### "No module named 'llama_cpp'"

```bash
pip uninstall llama-cpp-python -y
pip install llama-cpp-python --no-cache-dir
```

#### "CUDA out of memory"

```env
# Giảm N_GPU_LAYERS trong .env
N_GPU_LAYERS=20

# Hoặc giảm CTX_LEN
CTX_LEN=4096
```

#### "FAISS index not found"

```bash
# Rebuild index
python index_and_run.py --build-index --kb default
```

#### "Model file not found"

```bash
# Kiểm tra đường dẫn trong .env
ls -la models/model/
ls -la models/embedding/
```

#### "Port already in use"

```bash
# Windows
netstat -ano | findstr :8686
taskkill /PID <PID> /F

# Linux
lsof -i :8686
kill -9 <PID>
```

### 10.2 Kiểm Tra Logs

```bash
# Xem logs server
tail -f logs/rag.log

# Docker logs
docker logs -f rag-app
```

---

## 11. Performance Tuning

### 11.1 Cấu Hình Tối Ưu Theo RAM

**16GB RAM (CPU):**
```env
CTX_LEN=4096
N_THREADS=4
CHUNK_SIZE=800
TOP_K_DEFAULT=3
HYBRID_POOL=40
```

**32GB RAM (CPU):**
```env
CTX_LEN=8192
N_THREADS=8
CHUNK_SIZE=1200
TOP_K_DEFAULT=5
HYBRID_POOL=60
```

**32GB RAM + 8GB VRAM (GPU):**
```env
CTX_LEN=16384
N_GPU_LAYERS=99
N_THREADS=4
CHUNK_SIZE=1200
TOP_K_DEFAULT=5
HYBRID_POOL=80
```

### 11.2 Tối Ưu Tốc Độ

| Thay đổi | Tác động |
|----------|----------|
| Giảm `CTX_LEN` | Giảm RAM, tăng tốc |
| Tăng `N_GPU_LAYERS` | Tăng tốc (nếu có GPU) |
| Giảm `TOP_K_DEFAULT` | Giảm context, tăng tốc |
| Dùng model Q4 thay Q8 | Giảm RAM, tăng tốc, giảm chất lượng nhẹ |

### 11.3 Tối Ưu Chất Lượng

| Thay đổi | Tác động |
|----------|----------|
| Tăng `CTX_LEN` | Context lớn hơn, trả lời tốt hơn |
| Tăng `TOP_K_DEFAULT` | Nhiều context hơn |
| Dùng Vistral 7B | Tiếng Việt tốt hơn |
| Bật Reranker | Kết quả chính xác hơn |

---

## Tổng Kết

### Checklist Cài Đặt

- [ ] Clone repository
- [ ] Tạo và kích hoạt virtual environment
- [ ] Cài đặt dependencies (CPU hoặc GPU)
- [ ] Tải LLM model (GGUF)
- [ ] Tải Embedding model
- [ ] Tải Reranker model
- [ ] Tạo file `.env` với cấu hình phù hợp
- [ ] Copy tài liệu vào `data/default/`
- [ ] Build index
- [ ] Chạy server
- [ ] Truy cập `http://localhost:8686`

### Thời Gian Ước Tính

| Bước | Thời gian |
|------|-----------|
| Cài đặt dependencies | 5-10 phút |
| Tải models | 10-30 phút (tùy tốc độ mạng) |
| Build index (100 docs) | 2-5 phút |
| Khởi động server | 30-60 giây |

---

## Câu Hỏi Chưa Giải Quyết

1. **Model cụ thể nào bạn muốn sử dụng?** - Qwen 2.5 3B được khuyến nghị mặc định
2. **Số lượng tài liệu dự kiến?** - Ảnh hưởng đến RAM và thời gian build index
3. **Có cần SSL/HTTPS cho production?** - Cần thêm cấu hình Nginx với certbot

---

## 12. GPU Setup Chi Tiết (NVIDIA CUDA)

### 12.1 Kiểm Tra GPU Compatibility

```bash
# Kiểm tra GPU có được nhận không
nvidia-smi

# Output mong đợi:
# +-----------------------------------------------------------------------------+
# | NVIDIA-SMI 535.104.05   Driver Version: 535.104.05   CUDA Version: 12.2    |
# |-------------------------------+----------------------+----------------------+
# | GPU  Name        Persistence-M| Bus-Id        Disp.A | Volatile Uncorr. ECC |
# | Fan  Temp  Perf  Pwr:Usage/Cap|         Memory-Usage | GPU-Util  Compute M. |
# |===============================+======================+======================|
# |   0  NVIDIA GeForce ...  Off  | 00000000:01:00.0  On |                  N/A |
# | 30%   45C    P8    10W / 170W |    500MiB /  8192MiB |      0%      Default |
# +-------------------------------+----------------------+----------------------+
```

**Yêu cầu tối thiểu:**
| Thành phần | Tối thiểu | Khuyến nghị |
|------------|-----------|-------------|
| CUDA Compute Capability | 6.1 (Pascal) | 7.5+ (Turing/Ampere) |
| VRAM | 4 GB | 8+ GB |
| Driver Version | 450.80+ | 525.0+ |

### 12.2 Cài Đặt CUDA Toolkit

#### Windows

1. **Tải CUDA Toolkit** từ [NVIDIA Developer](https://developer.nvidia.com/cuda-downloads)
2. Chọn: Windows → x86_64 → 11/10 → exe (local)
3. Chạy installer, chọn **Custom** → chỉ chọn:
   - CUDA Runtime
   - CUDA Development
   - cuBLAS
4. Verify:
```powershell
nvcc --version
# cuda_12.x ...
```

#### Linux (Ubuntu/Debian)

```bash
# Thêm NVIDIA repository
wget https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2204/x86_64/cuda-keyring_1.1-1_all.deb
sudo dpkg -i cuda-keyring_1.1-1_all.deb
sudo apt-get update

# Cài đặt CUDA Toolkit
sudo apt-get install cuda-toolkit-12-2

# Thêm vào PATH (~/.bashrc)
export PATH=/usr/local/cuda-12.2/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/cuda-12.2/lib64:$LD_LIBRARY_PATH

# Reload
source ~/.bashrc

# Verify
nvcc --version
```

### 12.3 Cài Đặt cuDNN

#### Windows

1. Tải cuDNN từ [NVIDIA cuDNN](https://developer.nvidia.com/cudnn) (cần đăng ký)
2. Giải nén và copy vào thư mục CUDA:
```powershell
# Giả sử CUDA installed tại C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2
copy cudnn-windows-x86_64-*\bin\*.dll "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\bin"
copy cudnn-windows-x86_64-*\include\*.h "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\include"
copy cudnn-windows-x86_64-*\lib\x64\*.lib "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\lib\x64"
```

#### Linux

```bash
# Tải cuDNN .deb package
sudo dpkg -i cudnn-local-repo-ubuntu2204-8.9.x.x_1.0-1_amd64.deb
sudo cp /var/cudnn-local-repo-*/cudnn-local-*-keyring.gpg /usr/share/keyrings/
sudo apt-get update
sudo apt-get install libcudnn8 libcudnn8-dev
```

### 12.4 Cài Đặt llama-cpp-python với CUDA

```bash
# Gỡ version cũ
pip uninstall llama-cpp-python -y

# Windows - PowerShell
$env:CMAKE_ARGS="-DGGML_CUDA=on"
pip install llama-cpp-python --no-cache-dir --force-reinstall

# Linux/macOS
CMAKE_ARGS="-DGGML_CUDA=on" pip install llama-cpp-python --no-cache-dir --force-reinstall
```

### 12.5 Verify GPU Support

```python
# test_gpu.py
from llama_cpp import Llama

# Tạo model với GPU layers
llm = Llama(
    model_path="models/model/qwen2.5-3b-instruct.Q4_K_M.gguf",
    n_gpu_layers=99,  # Offload tất cả layers lên GPU
    n_ctx=4096,
    verbose=True  # Xem log để verify GPU usage
)

# Nếu thấy "offloaded X/Y layers to GPU" → GPU hoạt động
response = llm("Hello, how are you?", max_tokens=50)
print(response)
```

**Output mong đợi:**
```
llm_load_tensors: offloaded 32/32 layers to GPU
llm_load_tensors: VRAM used: 2048.00 MB
```

### 12.6 Troubleshooting GPU

#### "CUDA not found"
```bash
# Kiểm tra CUDA path
echo $PATH | grep cuda  # Linux
echo %PATH% | findstr cuda  # Windows

# Thêm vào PATH nếu thiếu
# Windows: System Properties → Environment Variables → Path → Add CUDA bin
```

#### "CUDA out of memory"
```env
# Giảm layers offload
N_GPU_LAYERS=20

# Hoặc giảm context
CTX_LEN=4096

# Hoặc dùng model nhỏ hơn (Q4 thay Q8)
```

#### "cuBLAS not found"
```bash
# Windows: Reinstall CUDA với cuBLAS component
# Linux:
sudo apt-get install libcublas-12-2
```

### 12.7 Bảng VRAM Usage Theo Model

| Model | Quantization | VRAM (full offload) |
|-------|--------------|---------------------|
| Qwen 2.5 3B | Q4_K_M | ~2.5 GB |
| Qwen 2.5 3B | Q8_0 | ~4 GB |
| Vistral 7B | Q4_K_M | ~5 GB |
| Llama 3.1 8B | Q4_K_M | ~6 GB |
| Gemma 2 9B | Q4_K_M | ~7 GB |

---

## 13. Advanced RAG Features

### 13.1 RAG Fusion (Phase 1)

RAG Fusion sử dụng **Reciprocal Rank Fusion (RRF)** để kết hợp kết quả từ nhiều query variants.

#### Cách Hoạt Động

```
┌─────────────┐
│ User Query  │
└──────┬──────┘
       │
       ▼
┌──────────────────┐
│ Query Expansion  │ ← LLM hoặc rule-based
│ (3 variants)     │
└────────┬─────────┘
         │
    ┌────┴────┬────────┐
    ▼         ▼        ▼
┌───────┐ ┌───────┐ ┌───────┐
│Query 1│ │Query 2│ │Query 3│
└───┬───┘ └───┬───┘ └───┬───┘
    │         │        │
    ▼         ▼        ▼
┌───────┐ ┌───────┐ ┌───────┐
│Results│ │Results│ │Results│
└───┬───┘ └───┬───┘ └───┬───┘
    │         │        │
    └────┬────┴────────┘
         ▼
┌─────────────────┐
│   RRF Fusion    │ ← Kết hợp rankings
│   (k=60)        │
└────────┬────────┘
         ▼
┌─────────────────┐
│ Final Results   │
└─────────────────┘
```

#### Cấu Hình

```env
# Bật RAG Fusion
USE_RAG_FUSION=true

# RRF parameter (60 là giá trị tối ưu phổ biến)
RRF_K=60

# Số query variants tối đa
MAX_QUERY_VARIANTS=3

# Dùng LLM để expand query (chất lượng cao hơn)
USE_LLM_QUERY_EXPANSION=true
```

#### Khi Nào Nên Bật

| Trường hợp | Nên bật | Lý do |
|------------|---------|-------|
| Query phức tạp, mơ hồ | ✅ | Tăng recall |
| Query đơn giản, cụ thể | ❌ | Overhead không cần thiết |
| KB lớn (>1000 docs) | ✅ | Tìm kiếm toàn diện hơn |
| Yêu cầu latency thấp | ❌ | Tăng thời gian xử lý ~2-3x |

### 13.2 CRAG-lite (Phase 2)

**Corrective RAG** đánh giá chất lượng context trước khi đưa vào LLM.

#### Cách Hoạt Động

```
┌─────────────┐
│ Retrieved   │
│ Passages    │
└──────┬──────┘
       │
       ▼
┌──────────────────┐
│ Relevance Check  │ ← LLM đánh giá 0-1
│ (threshold=0.5)  │
└────────┬─────────┘
         │
    ┌────┴────┐
    │         │
    ▼         ▼
 Score≥0.5  Score<0.5
    │         │
    ▼         ▼
┌───────┐ ┌───────────┐
│ Keep  │ │  Retry    │ ← Query lại với filter
└───────┘ │ (max 1x)  │
          └───────────┘
```

#### Cấu Hình

```env
# Bật CRAG evaluation
USE_CRAG_EVALUATION=true

# Ngưỡng relevance (0-1)
CRAG_THRESHOLD=0.5

# Số lần retry nếu context kém
CRAG_MAX_RETRIES=1

# Số passages đánh giá mỗi batch
CRAG_BATCH_SIZE=5
```

#### Trade-offs

| Pros | Cons |
|------|------|
| Loại bỏ context không liên quan | Tăng latency (LLM call thêm) |
| Giảm hallucination | Tốn tokens cho evaluation |
| Cải thiện answer quality | Có thể loại bỏ context hữu ích nếu threshold quá cao |

### 13.3 Graph RAG (Phase 3) - Experimental

**Graph RAG** xây dựng knowledge graph từ documents để tăng cường retrieval.

#### Cấu Hình

```env
# Bật Graph RAG (experimental)
USE_GRAPH_RAG=true

# Số hops trong graph traversal
GRAPH_HOPS=2

# Số entities trả về từ graph
GRAPH_TOP_K=5

# Trọng số kết hợp graph results
GRAPH_MERGE_WEIGHT=0.3
```

**Lưu ý:** Graph RAG yêu cầu:
- Build graph index riêng (chưa auto)
- RAM cao hơn để lưu graph
- Entity extraction pipeline

### 13.4 Bảng So Sánh RAG Enhancements

| Feature | Latency Impact | Quality Impact | RAM Impact | Khi nào dùng |
|---------|----------------|----------------|------------|--------------|
| Baseline | - | ★★★☆☆ | - | Mặc định |
| RAG Fusion | +100-200% | ★★★★☆ | +10% | Query mơ hồ |
| CRAG-lite | +50-100% | ★★★★☆ | +5% | Cần accuracy cao |
| Graph RAG | +200-300% | ★★★★★ | +50% | Multi-hop reasoning |

### 13.5 Cấu Hình Kết Hợp

```env
# Production: Quality-focused
USE_RAG_FUSION=true
RRF_K=60
MAX_QUERY_VARIANTS=3
USE_LLM_QUERY_EXPANSION=true
USE_CRAG_EVALUATION=true
CRAG_THRESHOLD=0.5
USE_GRAPH_RAG=false

# Production: Speed-focused
USE_RAG_FUSION=false
USE_CRAG_EVALUATION=false
USE_GRAPH_RAG=false
```

---

## 14. Monitoring & Logging

### 14.1 Prometheus Metrics

Hệ thống expose metrics tại `/api/v1/metrics` theo format Prometheus.

#### Metrics Có Sẵn

| Metric | Type | Mô tả |
|--------|------|-------|
| `rag_uptime_seconds` | Gauge | Thời gian server chạy |
| `rag_requests_total` | Counter | Tổng số requests |
| `rag_request_duration_seconds` | Histogram | Thời gian xử lý request |
| `rag_llm_tokens_total` | Counter | Tổng tokens đã generate |
| `rag_search_latency_seconds` | Histogram | Latency của search |

#### Cấu Hình Prometheus

File `docker/prometheus.yml`:
```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'rag-app'
    static_configs:
      - targets: ['rag-app:8000']
    metrics_path: '/api/v1/metrics'
    scrape_interval: 10s

  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']
```

### 14.2 Grafana Dashboard

#### Chạy Grafana với Docker

```bash
# Chạy stack monitoring
docker-compose --profile monitoring up -d

# Truy cập Grafana
# http://localhost:3000
# Username: admin
# Password: admin (đổi ngay sau login)
```

#### Import Dashboard

1. Truy cập Grafana → Dashboards → Import
2. Upload JSON hoặc nhập dashboard ID
3. Chọn Prometheus data source

#### Dashboard Panels Khuyến Nghị

**Panel 1: Request Rate**
```promql
rate(rag_requests_total[5m])
```

**Panel 2: Response Time P95**
```promql
histogram_quantile(0.95, rate(rag_request_duration_seconds_bucket[5m]))
```

**Panel 3: Error Rate**
```promql
rate(rag_requests_total{status="error"}[5m]) / rate(rag_requests_total[5m]) * 100
```

**Panel 4: Memory Usage**
```promql
process_resident_memory_bytes / 1024 / 1024
```

### 14.3 Health Checks

#### Endpoints

| Endpoint | Mục đích | Response |
|----------|----------|----------|
| `/api/v1/health` | Full health check | JSON với status tất cả components |
| `/api/v1/health/live` | K8s liveness | `{"status": "ok"}` |
| `/api/v1/health/ready` | K8s readiness | `{"status": "ready/not_ready"}` |

#### Kiểm Tra Health

```bash
# Full health check
curl http://localhost:8686/api/v1/health | jq

# Output:
{
  "success": true,
  "data": {
    "status": "healthy",
    "timestamp": "2026-01-10T23:54:00",
    "version": "2.0",
    "uptime_seconds": 3600.5,
    "components": {
      "llm": {"name": "llm", "status": "healthy", "latency_ms": 0.5},
      "embedding": {"name": "embedding", "status": "healthy", "latency_ms": 0.3},
      "kb_manager": {"name": "kb_manager", "status": "healthy", "latency_ms": 1.2},
      "storage": {"name": "storage", "status": "healthy"}
    },
    "system": {
      "cpu": {"count": 8, "percent": 15.5},
      "memory": {"total_gb": 32, "available_gb": 20, "used_percent": 37.5}
    }
  }
}
```

### 14.4 Logging

#### Log Levels

```env
# Trong .env
LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR, CRITICAL
DEBUG_MODE=false
```

#### Xem Logs

```bash
# Server logs
tail -f logs/rag.log

# Filter errors
grep -i error logs/rag.log

# Docker logs
docker logs -f rag-app --since 10m
```

#### Log Format

```
2026-01-10 23:54:00 INFO  [index_and_run] Server starting on 0.0.0.0:8686
2026-01-10 23:54:05 INFO  [ask] Query received: "Xin chào" (kb=default)
2026-01-10 23:54:06 INFO  [search] Hybrid search completed: 5 results in 0.45s
2026-01-10 23:54:08 INFO  [ask] Response generated in 2.3s (tokens=150)
```

### 14.5 Debug Dashboard

Truy cập `/static/enhanced_debug_dashboard.html` để xem:
- Real-time request tracing
- Search pipeline visualization
- LLM response timing
- Error logs

### 14.6 Alerting (Prometheus Alertmanager)

#### Alerting Rules

Tạo file `docker/alert.rules.yml`:
```yaml
groups:
  - name: rag-alerts
    rules:
      - alert: HighErrorRate
        expr: rate(rag_requests_total{status="error"}[5m]) > 0.1
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "High error rate detected"
          description: "Error rate is {{ $value }}%"

      - alert: SlowResponses
        expr: histogram_quantile(0.95, rate(rag_request_duration_seconds_bucket[5m])) > 10
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Slow response times"
          description: "P95 latency is {{ $value }}s"

      - alert: HighMemoryUsage
        expr: process_resident_memory_bytes / 1024 / 1024 / 1024 > 28
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High memory usage"
          description: "Memory usage is {{ $value }}GB"
```

### 14.7 Monitoring Stack Complete

```bash
# Chạy full monitoring stack
docker-compose --profile monitoring up -d

# URLs:
# - App: http://localhost:8686
# - Prometheus: http://localhost:9090
# - Grafana: http://localhost:3000

# Verify Prometheus targets
curl http://localhost:9090/api/v1/targets

# Query metrics
curl 'http://localhost:9090/api/v1/query?query=rag_uptime_seconds'
```

---

## Tổng Kết Mở Rộng

### Checklist GPU Setup

- [ ] Kiểm tra GPU compatibility (`nvidia-smi`)
- [ ] Cài đặt CUDA Toolkit 11.7+
- [ ] Cài đặt cuDNN 8.6+
- [ ] Reinstall llama-cpp-python với CUDA
- [ ] Verify GPU offload hoạt động
- [ ] Cấu hình `N_GPU_LAYERS` trong .env

### Checklist Advanced RAG

- [ ] Đánh giá cần RAG Fusion không (query complexity)
- [ ] Đánh giá cần CRAG không (accuracy requirement)
- [ ] Test với baseline trước
- [ ] Enable features dần dần, đo impact

### Checklist Monitoring

- [ ] Chạy Prometheus + Grafana (Docker Compose)
- [ ] Import Grafana dashboards
- [ ] Cấu hình alerting rules
- [ ] Verify health checks hoạt động
- [ ] Setup log rotation

---

*Tạo bởi: Brainstorm Agent | Ngày: 2026-01-10 | Phiên bản mở rộng*
