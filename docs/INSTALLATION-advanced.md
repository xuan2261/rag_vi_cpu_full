# Hướng Dẫn Cài Đặt - Nâng Cao

Phần nâng cao của hướng dẫn cài đặt, bao gồm GPU setup, Advanced RAG, Monitoring và Production deployment.

---

## Mục Lục

1. [GPU Setup (NVIDIA CUDA)](#1-gpu-setup-nvidia-cuda)
2. [Advanced RAG Features](#2-advanced-rag-features)
3. [Monitoring & Logging](#3-monitoring--logging)
4. [Triển Khai Production](#4-triển-khai-production)
5. [Nâng Cấp](#5-nâng-cấp)
6. [Gỡ Cài Đặt](#6-gỡ-cài-đặt)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. GPU Setup (NVIDIA CUDA)

### 1.1 Yêu Cầu GPU

| Thành phần | Tối thiểu | Khuyến nghị |
|------------|-----------|-------------|
| **GPU** | GTX 1060 6GB | RTX 3060 12GB+ |
| **VRAM** | 4 GB | 8+ GB |
| **CUDA** | 11.7+ | 12.0+ |
| **cuDNN** | 8.6+ | 8.9+ |

### 1.2 Kiểm Tra GPU Compatibility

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

### 1.3 Cài Đặt CUDA Toolkit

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

### 1.4 Cài Đặt cuDNN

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

### 1.5 Cài Đặt llama-cpp-python với CUDA

```bash
# Gỡ version cũ
pip uninstall llama-cpp-python -y

# Windows - PowerShell
$env:CMAKE_ARGS="-DGGML_CUDA=on"
pip install llama-cpp-python --no-cache-dir --force-reinstall

# Linux
CMAKE_ARGS="-DGGML_CUDA=on" pip install llama-cpp-python --no-cache-dir --force-reinstall
```

### 1.6 Cấu Hình GPU trong .env

```env
# GPU Configuration
N_GPU_LAYERS=99    # Offload tất cả layers lên GPU (0=CPU only)
CTX_LEN=16384      # Có thể tăng khi dùng GPU
```

### 1.7 Verify GPU Support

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

### 1.8 VRAM Usage Theo Model

| Model | Quantization | VRAM |
|-------|--------------|------|
| Qwen 2.5 3B | Q4_K_M | ~2.5 GB |
| Vistral 7B | Q4_K_M | ~5 GB |
| Llama 3.1 8B | Q4_K_M | ~6 GB |

---

## 2. Advanced RAG Features

### 2.1 RAG Fusion

RAG Fusion sử dụng **Reciprocal Rank Fusion (RRF)** để kết hợp kết quả từ nhiều query variants. Implementation: `core/async_search.py` + `core/rrf_fusion.py`.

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

### 2.2 CRAG-lite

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

### 2.3 Graph RAG (Experimental)

```env
# Bật Graph RAG
USE_GRAPH_RAG=true
GRAPH_HOPS=2           # Số hops traversal
GRAPH_TOP_K=5          # Entities trả về
GRAPH_MERGE_WEIGHT=0.3 # Trọng số merge
```

### 2.4 Bảng So Sánh

| Feature | Latency | Quality | RAM | Use Case |
|---------|---------|---------|-----|----------|
| Baseline | - | ★★★☆☆ | - | Mặc định |
| RAG Fusion | +100-200% | ★★★★☆ | +10% | Query mơ hồ |
| CRAG-lite | +50-100% | ★★★★☆ | +5% | Cần accuracy |
| Graph RAG | +200-300% | ★★★★★ | +50% | Multi-hop |

### 2.5 Cấu Hình Khuyến Nghị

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

## 3. Monitoring & Logging

### 3.1 Prometheus Metrics

Metrics tại `/api/v1/metrics` (text/plain) và `/api/v1/metrics/json` (JSON):

| Metric | Type | Mô tả |
|--------|------|-------|
| `rag_uptime_seconds` | Gauge | Thời gian chạy |
| `rag_requests_total` | Counter | Tổng requests (label: `status`) |
| `rag_request_duration_seconds` | Histogram | Latency phân bổ |
| `rag_cpu_percent` | Gauge | CPU usage |
| `rag_memory_used_percent` | Gauge | Memory usage |

Xem thêm: `routes/logging_metrics_routes.py`, `routes/api_v1.py`.

### 3.2 Chạy Monitoring Stack

```bash
# Với Docker Compose
docker-compose --profile monitoring up -d

# URLs:
# - App: http://localhost:8686
# - Prometheus: http://localhost:9090
# - Grafana: http://localhost:3000 (admin/admin)
```

### 3.3 Health Checks

| Endpoint | Mục đích |
|----------|----------|
| `/api/v1/health` | Full health check |
| `/api/v1/health/live` | K8s liveness |
| `/api/v1/health/ready` | K8s readiness |

```bash
curl http://localhost:8686/api/v1/health | jq
```

### 3.4 Grafana Dashboards

**Panel queries:**
```promql
# Request Rate
rate(rag_requests_total[5m])

# P95 Latency
histogram_quantile(0.95, rate(rag_request_duration_seconds_bucket[5m]))

# Error Rate
rate(rag_requests_total{status="error"}[5m]) / rate(rag_requests_total[5m]) * 100
```

### 3.5 Alerting Rules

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

---

## 4. Triển Khai Production

### 4.1 Systemd Service (Linux)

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
ExecStart=/opt/hvhq-rag/.venv/bin/uvicorn index_and_run:app --host 0.0.0.0 --port 8686 --workers 1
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

### 4.2 Nginx Reverse Proxy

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

### 4.3 Cấu Hình Firewall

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

## 5. Nâng Cấp

### 5.1 Backup Trước Khi Nâng Cấp

```bash
# Backup data và index
cp -r data data.backup
cp -r index index.backup

# Backup config
cp .env .env.backup
cp app_config.json app_config.json.backup
```

### 5.2 Nâng Cấp Code

```bash
# Pull changes
git pull origin master

# Cập nhật dependencies
pip install -r requirements.txt --upgrade

# Restart server
sudo systemctl restart hvhq-rag
```

### 5.3 Migrate Database (nếu cần)

```bash
# Rebuild indices nếu format thay đổi
python index_and_run.py --build-index --kb default
```

---

## 6. Gỡ Cài Đặt

### 6.1 Dừng Services

```bash
# Systemd
sudo systemctl stop hvhq-rag
sudo systemctl disable hvhq-rag
sudo rm /etc/systemd/system/hvhq-rag.service

# Docker
docker-compose down
docker rmi hvhq-rag:latest
```

### 6.2 Xóa Files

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

## 7. Troubleshooting

### 7.1 Common Issues

#### Lỗi: "No module named 'llama_cpp'"

```bash
# Cài đặt lại với cmake (flag đúng cho llama.cpp hiện tại)
pip uninstall llama-cpp-python
CMAKE_ARGS="-DGGML_BLAS=ON" pip install llama-cpp-python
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

### 7.2 GPU Troubleshooting

| Lỗi | Giải pháp |
|-----|-----------|
| CUDA not found | Kiểm tra PATH, reinstall CUDA |
| CUDA out of memory | Giảm `N_GPU_LAYERS` hoặc `CTX_LEN` |
| cuBLAS not found | `sudo apt-get install libcublas-12-2` |

### 7.3 Cấu Hình Tối Ưu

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

## Tài Liệu Liên Quan

- [INSTALLATION.md](./INSTALLATION.md) - Cài đặt cơ bản