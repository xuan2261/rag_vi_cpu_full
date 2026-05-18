# Hướng Dẫn Cài Đặt - HVHQ RAG Assistant

Hướng dẫn chi tiết cách cài đặt và triển khai hệ thống RAG tiếng Việt.

**Phiên bản:** 2.5.1 | **Cập nhật:** Tháng 02/2025

---

## Mục Lục

1. [Yêu Cầu Hệ Thống](#1-yêu-cầu-hệ-thống)
2. [Cài Đặt Cơ Bản](#2-cài-đặt-cơ-bản)
3. [Cấu Hình](#3-cấu-hình)
4. [Cài Đặt Models](#4-cài-đặt-models)
5. [Chạy Ứng Dụng](#5-chạy-ứng-dụng)
6. [Triển Khai Docker](#6-triển-khai-docker)
7. [Xác Minh Cài Đặt](#7-xác-minh-cài-đặt)

---

## 1. Yêu Cầu Hệ Thống

### 1.1 Phần Cứng Tối Thiểu

| Thành phần | Tối thiểu | Khuyến nghị |
|------------|-----------|-------------|
| **CPU** | 4 cores | 8+ cores |
| **RAM** | 16 GB | 32 GB |
| **Disk** | 20 GB | 50+ GB |
| **GPU** | Không cần | NVIDIA RTX 3060+ (optional) |

### 1.2 Hệ Điều Hành

- ✅ Windows 10/11 (64-bit)
- ✅ Ubuntu 20.04/22.04 LTS
- ✅ CentOS 8+
- ✅ macOS 12+ (Intel/Apple Silicon)

### 1.3 Phần Mềm

| Software | Phiên bản |
|----------|-----------|
| Python | 3.10 - 3.11 (QUAN TRỌNG: không dùng 3.12+) |
| pip | 22.0+ |
| Git | 2.30+ |
| Git LFS | 3.0+ (để tải models) |
| Docker (optional) | 20.10+ |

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
# ====================================

# --- LLM Configuration ---
CTX_LEN=16384
MAX_TOKENS=2048
TEMPERATURE=0.3
TOP_P=0.9
TOP_K_SAMPLING=40
N_THREADS=4

# --- Processing ---
CHUNK_SIZE=512
TOP_K_DEFAULT=5
HYBRID_POOL=100

# --- Server ---
HOST=0.0.0.0
PORT=8000
# PORT=8686  # override phổ biến trong môi trường nội bộ

# --- Logging ---
LOG_LEVEL=INFO
DEBUG_MODE=false
```

### 3.2 Giải Thích Cấu Hình

> Các biến `DATA_DIR`, `INDEX_DIR`, `CHUNK_OVERLAP` không phải env vars của `RAGConfig` — đường dẫn nội bộ được hard-code theo project root. Xem [config-parameters-reference.md](./config-parameters-reference.md) để biết danh sách đầy đủ.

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
| `CHUNK_SIZE` | Kích thước chunk (ký tự) | 400-1200 |
| `TOP_K_DEFAULT` | Số kết quả tìm kiếm mặc định | 3-10 |

---

## 4. Cài Đặt Models

### 4.1 Cấu Trúc Thư Mục

```
models/
├── model/
│   └── Qwen2.5-3B-Instruct-Q5_K_M.gguf   # Default LLM
├── embedding/
│   └── bge-m3/
│       ├── config.json
│       ├── model.safetensors
│       └── tokenizer.json
└── bge-reranker-v2-m3/                    # Reranker ở repo root (không phải models/reranker/)
    ├── config.json
    └── model.safetensors
```

### 4.2 Tải LLM Models (v2.5.1)

**Models hiện có (trong `models/model/`):**
| Model | Size | Use Case |
|-------|------|----------|
| Qwen2.5-3B-Instruct-Q5_K_M.gguf | ~2GB | Default |
| Gemma-4-E2B-it-Q4_K_M.gguf | ~2.9GB | Legal domain |

**Tải thủ công từ Hugging Face:**

```bash
# Tạo thư mục
mkdir -p models/model

# Tải Qwen2.5-3B (default)
wget -O models/model/Qwen2.5-3B-Instruct-Q5_K_M.gguf \
  "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct.Q5_K_M.gguf"
```

**Các model khuyến nghị:**

| Model | RAM | Chất lượng | Link |
|-------|-----|------------|------|
| Qwen2.5-3B Q5 | 4GB | Xuất sắc | [HuggingFace](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF) |
| Gemma-4-E2B Q4 | 4GB | Tốt (Legal) | [HuggingFace](https://huggingface.co/google/gemma-4-2b-it-GGUF) |
| Vistral 7B Q4 | 8GB | Rất tốt (Tiếng Việt) | [HuggingFace](https://huggingface.co/vilm/vistral-7b-chat-GGUF) |

### 4.3 Tải Embedding Model

```bash
# Tạo thư mục
mkdir -p models/embedding

# Clone model
git lfs install
git clone https://huggingface.co/BAAI/bge-m3 models/embedding/bge-m3
```

**Các embedding model khuyến nghị:**

| Model | Dimension | Ngôn ngữ |
|-------|-----------|----------|
| bge-m3 | 1024 | Đa ngôn ngữ (tốt cho Tiếng Việt) |
| bge-large-zh-v2.5 | 1024 | Tiếng Trung/Đa ngôn ngữ |
| multilingual-e5-large | 1024 | Đa ngôn ngữ |

### 4.4 Tải Reranker Model (Optional)

```bash
# Reranker đặt ở REPO ROOT (không phải models/reranker/)
git clone https://huggingface.co/BAAI/bge-reranker-v2-m3 \
  models/bge-reranker-v2-m3
```

> `RERANKER_PATH` trong `core/config_values.py` mặc định trỏ tới `models/bge-reranker-v2-m3` (repo root), không phải `models/reranker/`.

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

## 7. Xác Minh Cài Đặt

### 7.1 Kiểm Tra Health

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

### 7.2 Kiểm Tra API

```bash
curl -X POST http://localhost:8686/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Xin chào", "kb": "default"}'
```

### 7.3 Chạy Tests

```bash
# Chạy tất cả tests
pytest tests/ -v

# Chạy test cụ thể
pytest tests/test_ask_validation.py -v
```

---

## Tài Liệu Liên Quan

- [INSTALLATION-advanced.md](./INSTALLATION-advanced.md) - GPU setup, Advanced RAG, Prometheus/Grafana, Production deployment