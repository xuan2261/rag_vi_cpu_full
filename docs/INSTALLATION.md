# Hướng Dẫn Cài Đặt - HVHQ RAG Assistant

Hướng dẫn chi tiết cách cài đặt và triển khai hệ thống RAG tiếng Việt.

**Phiên bản:** 2.3.0 | **Cập nhật:** Tháng 01/2026

---

## Mục Lục

1. [Yêu Cầu Hệ Thống](#1-yêu-cầu-hệ-thống)
2. [Cài Đặt Cơ Bản](#2-cài-đặt-cơ-bản)
3. [Cấu Hình](#3-cấu-hình)
4. [Cài Đặt Models](#4-cài-đặt-models)
5. [Chạy Ứng Dụng](#5-chạy-ứng-dụng)
6. [Triển Khai Docker](#6-triển-khai-docker)
7. [Triển Khai Production](#7-triển-khai-production)
8. [Xác Minh Cài Đặt](#8-xác-minh-cài-đặt)
9. [Nâng Cấp](#9-nâng-cấp)
10. [Gỡ Cài Đặt](#10-gỡ-cài-đặt)
11. [GPU Setup (NVIDIA CUDA)](#11-gpu-setup-nvidia-cuda)
12. [Advanced RAG Features](#12-advanced-rag-features)
13. [Monitoring & Logging](#13-monitoring--logging)

---

## 1. Yêu Cầu Hệ Thống

### 1.1 Phần Cứng Tối Thiểu

| Thành phần | Tối thiểu | Khuyến nghị |
|------------|-----------|-------------|
| **CPU** | 4 cores | 8+ cores |
| **RAM** | 16 GB | 32 GB |
| **Disk** | 20 GB | 50+ GB |
| **GPU** | Không cần | NVIDIA RTX 3060+ (optional) |

### 1.2 Phần Cứng GPU (Optional)

| Thành phần | Tối thiểu | Khuyến nghị |
|------------|-----------|-------------|
| **GPU** | GTX 1060 6GB | RTX 3060 12GB+ |
| **VRAM** | 4 GB | 8+ GB |
| **CUDA** | 11.7+ | 12.0+ |
| **cuDNN** | 8.6+ | 8.9+ |

### 1.3 Hệ Điều Hành

- ✅ Windows 10/11 (64-bit)
- ✅ Ubuntu 20.04/22.04 LTS
- ✅ CentOS 8+
- ✅ macOS 12+ (Intel/Apple Silicon)

### 1.4 Phần Mềm

| Software | Phiên bản |
|----------|-----------|
| Python | 3.10 - 3.11 (QUAN TRỌNG: không dùng 3.12+) |
| pip | 22.0+ |
| Git | 2.30+ |
| Git LFS | 3.0+ (để tải models) |
| Docker (optional) | 20.10+ |
| CUDA Toolkit (optional) | 11.7+ |

---

## 2. Cài Đặt Cơ Bản

### 2.1 Clone Repository

```bash
# Clone project
git clone <repository-url>
cd rag_vi_cpu_full
```

### 2.2 Tạo Virtual Environment

**Windows (PowerShell):**
```powershell
# Tạo venv
python -m venv .venv

# Kích hoạt
.venv\Scripts\Activate.ps1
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

### 2.3 Cài Đặt Dependencies

```bash
# Upgrade pip
pip install --upgrade pip

# Cài đặt dependencies
pip install -r requirements.txt
```

### 2.4 Kiểm Tra Cài Đặt

```bash
# Kiểm tra Python packages
pip list | grep -E "(fastapi|llama-cpp|faiss|sentence-transformers)"

# Kết quả mong đợi
# fastapi                 0.x.x
# llama-cpp-python        0.x.x
# faiss-cpu               1.x.x
# sentence-transformers   2.x.x
```

---

## 3. Cấu Hình

### 3.1 Tạo File .env

Tạo file `.env` từ template:

```bash
cp .env.example .env
```

Hoặc tạo mới với nội dung:

```env
# ============================================
# HVHQ RAG Assistant Configuration
# ============================================

# --- Directories ---
DATA_DIR=./data
INDEX_DIR=./index
LLM_MODELS_DIR=./models/llm
EMBEDDING_MODELS_DIR=./models/embedding
RERANKER_MODELS_DIR=./models/reranker

# --- LLM Configuration ---
CTX_LEN=16384
MAX_TOKENS=2048
TEMPERATURE=0.3
TOP_P=0.9
TOP_K_SAMPLING=40
N_THREADS=4

# --- Processing ---
CHUNK_SIZE=512
CHUNK_OVERLAP=50
TOP_K=5
HYBRID_POOL=100

# --- Server ---
HOST=0.0.0.0
PORT=8686

# --- Logging ---
LOG_LEVEL=INFO
DEBUG_MODE=false
```

### 3.2 Giải Thích Cấu Hình

#### Directories

| Biến | Mô tả | Mặc định |
|------|-------|----------|
| `DATA_DIR` | Thư mục chứa documents gốc | `./data` |
| `INDEX_DIR` | Thư mục chứa indices | `./index` |
| `LLM_MODELS_DIR` | Thư mục chứa LLM models | `./models/llm` |
| `EMBEDDING_MODELS_DIR` | Thư mục embedding models | `./models/embedding` |

#### LLM Configuration

| Biến | Mô tả | Giá trị |
|------|-------|---------|
| `CTX_LEN` | Context window size | 8192-32768 |
| `MAX_TOKENS` | Max tokens để generate | 512-4096 |
| `TEMPERATURE` | Độ sáng tạo (0=deterministic) | 0.0-1.0 |
| `N_THREADS` | Số CPU threads | 1-16 |

#### Processing

| Biến | Mô tả | Khuyến nghị |
|------|-------|-------------|
| `CHUNK_SIZE` | Kích thước chunk (ký tự) | 400-600 |
| `CHUNK_OVERLAP` | Overlap giữa chunks | 50-100 |
| `TOP_K` | Số kết quả tìm kiếm | 3-10 |

---

## 4. Cài Đặt Models

### 4.1 Cấu Trúc Thư Mục

```
models/
├── llm/
│   └── gemma-2b-it.Q4_K_M.gguf
├── embedding/
│   └── bge-m3/
│       ├── config.json
│       ├── model.safetensors
│       └── tokenizer.json
└── reranker/
    └── bge-reranker-base/
        ├── config.json
        └── model.safetensors
```

### 4.2 Tải LLM Model

**Option 1: Tải thủ công từ Hugging Face**

```bash
# Tạo thư mục
mkdir -p models/llm

# Tải model (ví dụ: Gemma 2B)
wget -O models/llm/gemma-2b-it.Q4_K_M.gguf \
  "https://huggingface.co/google/gemma-2b-it-GGUF/resolve/main/gemma-2b-it.Q4_K_M.gguf"
```

**Option 2: Sử dụng huggingface-cli**

```bash
pip install huggingface-hub

huggingface-cli download google/gemma-2b-it-GGUF \
  --local-dir models/llm \
  --include "*.gguf"
```

**Các model khuyến nghị:**

| Model | RAM | Chất lượng | Link |
|-------|-----|------------|------|
| Gemma 2B Q4 | 4GB | Tốt | [HuggingFace](https://huggingface.co/google/gemma-2b-it-GGUF) |
| Vistral 7B Q4 | 8GB | Rất tốt (Tiếng Việt) | [HuggingFace](https://huggingface.co/vilm/vistral-7b-chat-GGUF) |
| Llama 3 8B Q4 | 8GB | Xuất sắc | [HuggingFace](https://huggingface.co/meta-llama/Meta-Llama-3-8B-Instruct-GGUF) |

### 4.3 Tải Embedding Model

```bash
# Tạo thư mục
mkdir -p models/embedding

# Clone model
git lfs install
git clone https://huggingface.co/BAAI/bge-m3 models/embedding/bge-m3
```

**Hoặc sử dụng Python:**

```python
from sentence_transformers import SentenceTransformer

# Tải và lưu model
model = SentenceTransformer('BAAI/bge-m3')
model.save('models/embedding/bge-m3')
```

**Các embedding model khuyến nghị:**

| Model | Dimension | Ngôn ngữ |
|-------|-----------|----------|
| bge-m3 | 1024 | Đa ngôn ngữ (tốt cho Tiếng Việt) |
| multilingual-e5-large | 1024 | Đa ngôn ngữ |
| vietnamese-sbert | 768 | Tiếng Việt |

### 4.4 Tải Reranker Model (Optional)

```bash
mkdir -p models/reranker

git clone https://huggingface.co/BAAI/bge-reranker-base \
  models/reranker/bge-reranker-base
```

---

## 5. Chạy Ứng Dụng

### 5.1 Chuẩn Bị Data

```bash
# Tạo thư mục data
mkdir -p data/default

# Copy tài liệu vào
cp /path/to/documents/*.pdf data/default/
cp /path/to/documents/*.docx data/default/
```

### 5.2 Build Index

```bash
# Build index cho default KB
python index_and_run.py --build-index

# Build cho KB cụ thể
python index_and_run.py --build-index --kb quy_che
```

### 5.3 Chạy Server

**Development:**
```bash
python index_and_run.py
```

**Với Uvicorn (hot reload):**
```bash
uvicorn index_and_run:app --reload --host 0.0.0.0 --port 8686
```

**Production:**
```bash
uvicorn index_and_run:app --host 0.0.0.0 --port 8686 --workers 4
```

### 5.4 Truy Cập

Mở trình duyệt:
```
http://localhost:8686
```

---

## 6. Triển Khai Docker

### 6.1 Build Image

```bash
docker build -t hvhq-rag:latest .
```

### 6.2 Chạy Container

```bash
docker run -d \
  --name hvhq-rag \
  -p 8686:8686 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/index:/app/index \
  -v $(pwd)/models:/app/models \
  hvhq-rag:latest
```

### 6.3 Sử Dụng Docker Compose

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

### 6.4 Docker Compose File

```yaml
version: '3.8'

services:
  rag-app:
    build: .
    ports:
      - "8686:8686"
    volumes:
      - ./data:/app/data
      - ./index:/app/index
      - ./models:/app/models
      - ./logs:/app/logs
    environment:
      - HOST=0.0.0.0
      - PORT=8686
      - LOG_LEVEL=INFO
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8686/api/v1/health/live"]
      interval: 30s
      timeout: 10s
      retries: 3
```

---

## 7. Triển Khai Production

### 7.1 Sử Dụng Systemd (Linux)

Tạo file `/etc/systemd/system/hvhq-rag.service`:

```ini
[Unit]
Description=HVHQ RAG Assistant
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/opt/hvhq-rag
Environment="PATH=/opt/hvhq-rag/.venv/bin"
ExecStart=/opt/hvhq-rag/.venv/bin/uvicorn index_and_run:app --host 0.0.0.0 --port 8686 --workers 4
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Kích hoạt service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable hvhq-rag
sudo systemctl start hvhq-rag
sudo systemctl status hvhq-rag
```

### 7.2 Nginx Reverse Proxy

```nginx
server {
    listen 80;
    server_name rag.hvhq.edu.vn;

    location / {
        proxy_pass http://127.0.0.1:8686;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }

    # Static files caching
    location /static/ {
        proxy_pass http://127.0.0.1:8686/static/;
        expires 1d;
        add_header Cache-Control "public, immutable";
    }
}
```

### 7.3 Cấu Hình Firewall

```bash
# UFW (Ubuntu)
sudo ufw allow 8686/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# Firewalld (CentOS)
sudo firewall-cmd --add-port=8686/tcp --permanent
sudo firewall-cmd --reload
```

---

## 8. Xác Minh Cài Đặt

### 8.1 Kiểm Tra Health

```bash
curl http://localhost:8686/api/v1/health
```

**Expected output:**
```json
{
    "success": true,
    "data": {
        "status": "healthy",
        "components": {
            "llm": {"status": "healthy"},
            "embedding": {"status": "healthy"},
            "kb_manager": {"status": "healthy"}
        }
    }
}
```

### 8.2 Kiểm Tra API

```bash
curl -X POST http://localhost:8686/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Xin chào", "kb": "default"}'
```

### 8.3 Chạy Tests

```bash
# Chạy tất cả tests
pytest tests/ -v

# Chạy test cụ thể
pytest tests/test_ask_validation.py -v
```

### 8.4 Kiểm Tra Logs

```bash
# Xem logs
tail -f logs/rag.log

# Docker logs
docker logs -f hvhq-rag
```

---

## 9. Nâng Cấp

### 9.1 Backup Trước Khi Nâng Cấp

```bash
# Backup data và index
cp -r data data.backup
cp -r index index.backup

# Backup config
cp .env .env.backup
cp app_config.json app_config.json.backup
```

### 9.2 Nâng Cấp Code

```bash
# Pull changes
git pull origin master

# Cập nhật dependencies
pip install -r requirements.txt --upgrade

# Restart server
sudo systemctl restart hvhq-rag
```

### 9.3 Migrate Database (nếu cần)

```bash
# Rebuild indices nếu format thay đổi
python index_and_run.py --build-index --kb default
```

---

## 10. Gỡ Cài Đặt

### 10.1 Dừng Services

```bash
# Systemd
sudo systemctl stop hvhq-rag
sudo systemctl disable hvhq-rag
sudo rm /etc/systemd/system/hvhq-rag.service

# Docker
docker-compose down
docker rmi hvhq-rag:latest
```

### 10.2 Xóa Files

```bash
# Xóa virtual environment
rm -rf .venv

# Xóa data (CẨN THẬN!)
rm -rf data index logs

# Xóa models (CẨN THẬN!)
rm -rf models

# Xóa project
cd ..
rm -rf rag_vi_cpu_full
```

---

## Phụ Lục

### A. Troubleshooting Cài Đặt

#### Lỗi: "No module named 'llama_cpp'"

```bash
# Cài đặt lại với cmake
pip uninstall llama-cpp-python
CMAKE_ARGS="-DLLAMA_BLAS=ON" pip install llama-cpp-python
```

#### Lỗi: "FAISS not found"

```bash
pip uninstall faiss faiss-cpu faiss-gpu
pip install faiss-cpu
```

#### Lỗi: "Out of Memory"

- Giảm `CTX_LEN` trong .env
- Sử dụng model nhỏ hơn (Q4 thay vì Q8)
- Tăng swap space

### B. Cấu Hình Tối Ưu

**Cho máy 16GB RAM:**
```env
CTX_LEN=8192
MAX_TOKENS=1024
N_THREADS=4
CHUNK_SIZE=400
TOP_K=3
```

**Cho máy 32GB RAM:**
```env
CTX_LEN=16384
MAX_TOKENS=2048
N_THREADS=8
CHUNK_SIZE=512
TOP_K=5
```

---

*Hướng dẫn cài đặt - Phiên bản 2.3.0*
*Cập nhật: Tháng 01/2026*
*Khoa Kỹ thuật Cơ sở - Học viện Hải quân*

---

## 11. GPU Setup (NVIDIA CUDA)

### 11.1 Kiểm Tra GPU Compatibility

```bash
# Kiểm tra GPU
nvidia-smi

# Output mong đợi:
# +-----------------------------------------------------------------------------+
# | NVIDIA-SMI 535.x.x   Driver Version: 535.x.x   CUDA Version: 12.x         |
# | GPU  Name        ...  Memory-Usage ...                                     |
# +-----------------------------------------------------------------------------+
```

**CUDA Compute Capability tối thiểu:** 6.1 (Pascal) | Khuyến nghị: 7.5+ (Turing/Ampere)

### 11.2 Cài Đặt CUDA Toolkit

#### Windows

1. Tải CUDA Toolkit từ [NVIDIA Developer](https://developer.nvidia.com/cuda-downloads)
2. Chọn: Windows → x86_64 → 11/10 → exe (local)
3. Chạy installer, chọn **Custom** → CUDA Runtime, Development, cuBLAS
4. Verify: `nvcc --version`

#### Linux (Ubuntu)

```bash
# Thêm NVIDIA repository
wget https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2204/x86_64/cuda-keyring_1.1-1_all.deb
sudo dpkg -i cuda-keyring_1.1-1_all.deb
sudo apt-get update

# Cài đặt
sudo apt-get install cuda-toolkit-12-2

# Thêm vào PATH (~/.bashrc)
export PATH=/usr/local/cuda-12.2/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/cuda-12.2/lib64:$LD_LIBRARY_PATH
source ~/.bashrc
```

### 11.3 Cài Đặt cuDNN

#### Windows
1. Tải cuDNN từ [NVIDIA cuDNN](https://developer.nvidia.com/cudnn)
2. Giải nén và copy vào thư mục CUDA:
```powershell
copy cudnn-*\bin\*.dll "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\bin"
copy cudnn-*\include\*.h "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\include"
copy cudnn-*\lib\x64\*.lib "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\lib\x64"
```

#### Linux
```bash
sudo apt-get install libcudnn8 libcudnn8-dev
```

### 11.4 Cài Đặt llama-cpp-python với CUDA

```bash
# Gỡ version cũ
pip uninstall llama-cpp-python -y

# Windows - PowerShell
$env:CMAKE_ARGS="-DGGML_CUDA=on"
pip install llama-cpp-python --no-cache-dir --force-reinstall

# Linux
CMAKE_ARGS="-DGGML_CUDA=on" pip install llama-cpp-python --no-cache-dir --force-reinstall
```

### 11.5 Cấu Hình GPU trong .env

```env
# GPU Configuration
N_GPU_LAYERS=99    # Offload tất cả layers lên GPU (0=CPU only)
CTX_LEN=16384      # Có thể tăng khi dùng GPU
```

### 11.6 Verify GPU Support

```python
# test_gpu.py
from llama_cpp import Llama

llm = Llama(
    model_path="models/model/qwen2.5-3b-instruct.Q4_K_M.gguf",
    n_gpu_layers=99,
    n_ctx=4096,
    verbose=True
)
# Tìm dòng: "offloaded X/Y layers to GPU"
```

### 11.7 VRAM Usage Theo Model

| Model | Quantization | VRAM |
|-------|--------------|------|
| Qwen 2.5 3B | Q4_K_M | ~2.5 GB |
| Vistral 7B | Q4_K_M | ~5 GB |
| Llama 3.1 8B | Q4_K_M | ~6 GB |

### 11.8 Troubleshooting GPU

| Lỗi | Giải pháp |
|-----|-----------|
| CUDA not found | Kiểm tra PATH, reinstall CUDA |
| CUDA out of memory | Giảm `N_GPU_LAYERS` hoặc `CTX_LEN` |
| cuBLAS not found | `sudo apt-get install libcublas-12-2` |

---

## 12. Advanced RAG Features

### 12.1 RAG Fusion (Phase 1)

RAG Fusion sử dụng **Reciprocal Rank Fusion (RRF)** để kết hợp kết quả từ nhiều query variants.

```env
# Bật RAG Fusion
USE_RAG_FUSION=true
RRF_K=60                      # RRF parameter
MAX_QUERY_VARIANTS=3          # Số query variants
USE_LLM_QUERY_EXPANSION=true  # Dùng LLM để expand query
```

**Khi nào bật:**
- Query phức tạp, mơ hồ → ✅
- KB lớn (>1000 docs) → ✅
- Cần latency thấp → ❌ (tăng ~2-3x)

### 12.2 CRAG-lite (Phase 2)

**Corrective RAG** đánh giá chất lượng context trước khi đưa vào LLM.

```env
# Bật CRAG
USE_CRAG_EVALUATION=true
CRAG_THRESHOLD=0.5     # Ngưỡng relevance (0-1)
CRAG_MAX_RETRIES=1     # Số lần retry
CRAG_BATCH_SIZE=5      # Passages/batch
```

**Trade-offs:**
| Pros | Cons |
|------|------|
| Loại bỏ context không liên quan | Tăng latency |
| Giảm hallucination | Tốn tokens |

### 12.3 Graph RAG (Phase 3) - Experimental

```env
# Bật Graph RAG
USE_GRAPH_RAG=true
GRAPH_HOPS=2           # Số hops traversal
GRAPH_TOP_K=5          # Entities trả về
GRAPH_MERGE_WEIGHT=0.3 # Trọng số merge
```

### 12.4 Bảng So Sánh

| Feature | Latency | Quality | RAM | Use Case |
|---------|---------|---------|-----|----------|
| Baseline | - | ★★★☆☆ | - | Mặc định |
| RAG Fusion | +100-200% | ★★★★☆ | +10% | Query mơ hồ |
| CRAG-lite | +50-100% | ★★★★☆ | +5% | Cần accuracy |
| Graph RAG | +200-300% | ★★★★★ | +50% | Multi-hop |

### 12.5 Cấu Hình Khuyến Nghị

**Quality-focused:**
```env
USE_RAG_FUSION=true
USE_CRAG_EVALUATION=true
USE_GRAPH_RAG=false
```

**Speed-focused:**
```env
USE_RAG_FUSION=false
USE_CRAG_EVALUATION=false
USE_GRAPH_RAG=false
```

---

## 13. Monitoring & Logging

### 13.1 Prometheus Metrics

Metrics tại `/api/v1/metrics`:

| Metric | Type | Mô tả |
|--------|------|-------|
| `rag_uptime_seconds` | Gauge | Thời gian chạy |
| `rag_requests_total` | Counter | Tổng requests |
| `rag_request_duration_seconds` | Histogram | Latency |

### 13.2 Chạy Monitoring Stack

```bash
# Với Docker Compose
docker-compose --profile monitoring up -d

# URLs:
# - App: http://localhost:8686
# - Prometheus: http://localhost:9090
# - Grafana: http://localhost:3000 (admin/admin)
```

### 13.3 Health Checks

| Endpoint | Mục đích |
|----------|----------|
| `/api/v1/health` | Full health check |
| `/api/v1/health/live` | K8s liveness |
| `/api/v1/health/ready` | K8s readiness |

```bash
curl http://localhost:8686/api/v1/health | jq
```

### 13.4 Grafana Dashboards

**Panel queries:**
```promql
# Request Rate
rate(rag_requests_total[5m])

# P95 Latency
histogram_quantile(0.95, rate(rag_request_duration_seconds_bucket[5m]))

# Error Rate
rate(rag_requests_total{status="error"}[5m]) / rate(rag_requests_total[5m]) * 100
```

### 13.5 Logging

```env
LOG_LEVEL=INFO    # DEBUG, INFO, WARNING, ERROR
DEBUG_MODE=false
```

```bash
# Xem logs
tail -f logs/rag.log

# Docker
docker logs -f rag-app --since 10m
```

### 13.6 Alerting Rules

Tạo `docker/alert.rules.yml`:
```yaml
groups:
  - name: rag-alerts
    rules:
      - alert: HighErrorRate
        expr: rate(rag_requests_total{status="error"}[5m]) > 0.1
        for: 5m
        labels:
          severity: critical

      - alert: SlowResponses
        expr: histogram_quantile(0.95, rate(rag_request_duration_seconds_bucket[5m])) > 10
        for: 5m
        labels:
          severity: warning
```

### 13.7 Debug Dashboard

Truy cập `/static/enhanced_debug_dashboard.html`:
- Real-time request tracing
- Search pipeline visualization
- LLM response timing

---

## Phụ Lục
