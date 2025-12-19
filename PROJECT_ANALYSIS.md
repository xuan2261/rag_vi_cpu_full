# 📊 Phân Tích Toàn Diện Dự Án RAG Vietnamese CPU

> **Tài liệu phân tích dự án** - Tạo ngày: 16/12/2025  
> **Hệ thống RAG tiếng Việt** - Khoa Kỹ thuật Cơ sở, Học viện Hải Quân Việt Nam

---

## 🎯 Tổng Quan Dự Án

Dự án này là một **Hệ thống Chatbot RAG (Retrieval-Augmented Generation) tiếng Việt** được phát triển cho **Khoa Kỹ thuật Cơ sở - Học viện Hải Quân Việt Nam**.

### Đặc điểm chính
| Thuộc tính | Mô tả |
|------------|-------|
| **Mục đích** | Chatbot hỏi đáp dựa trên tài liệu nội bộ |
| **Môi trường** | Offline, chạy trên mạng LAN |
| **Phần cứng** | CPU-only (không yêu cầu GPU) |
| **Ngôn ngữ** | Ưu tiên tiếng Việt |
| **Framework** | FastAPI + llama-cpp-python + FAISS |

---

## 📁 Cấu Trúc Dự Án

```
rag_vi_cpu_full/
├── index_and_run.py           # 🔴 Main server (4343 dòng - FastAPI + RAG pipeline)
├── app_config.py              # ⚙️ Quản lý cấu hình (358 dòng)
├── kb_manager.py              # 📚 Quản lý Knowledge Base (595 dòng)
├── rag_logger.py              # 📝 Hệ thống logging
├── rag_debugger.py            # 🐛 Debug và tracing
├── model_performance_tracker.py # 📈 Theo dõi hiệu suất model
│
├── .env                       # Cấu hình môi trường
├── app_config.json            # Cấu hình ứng dụng (JSON)
├── system_prompt_vi.txt       # Prompt hệ thống tiếng Việt
│
├── data/                      # 📂 Thư mục chứa tài liệu
│   └── chucdanh/              # Knowledge Base "chức danh"
│
├── index/                     # 📂 Chỉ mục FAISS + BM25
│   └── chucdanh/              # Index cho KB "chức danh"
│
├── models/                    # 📂 Thư mục models
│   ├── model/                 # LLM models (GGUF)
│   │   ├── Arcee-VyLinh.Q4_K_M.gguf (~2GB)
│   │   └── qwen2.5-1.5b-instruct-q4_k_m.gguf (~1.1GB)
│   ├── embedding/             # Embedding models
│   │   └── vietnamese-bi-encoder/
│   └── bge-reranker-v2-m3/    # Reranker model
│
├── static/                    # 📂 Giao diện web
│   ├── index.html             # UI chính (90KB)
│   ├── logging_dashboard.html # Dashboard logging
│   └── enhanced_debug_dashboard.html # Debug dashboard
│
└── tools/                     # 📂 Công cụ phụ trợ
    └── pdf_to_txt.py          # Chuyển PDF sang TXT
```

---

## 🏗️ Kiến Trúc Hệ Thống

```
┌─────────────────────────────────────────────────────────────────────┐
│                        🖥️ Web UI (index.html)                       │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      🚀 FastAPI Server (:8008)                      │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                  │
│  │   /ask      │  │   /models   │  │   /debug    │                  │
│  └─────────────┘  └─────────────┘  └─────────────┘                  │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    ▼               ▼               ▼
         ┌─────────────────┐ ┌─────────────┐ ┌─────────────────┐
         │  Hybrid Search  │ │  Reranker   │ │ LLM Generation  │
         │ (FAISS + BM25)  │ │  BGE-v2-m3  │ │   llama-cpp     │
         └─────────────────┘ └─────────────┘ └─────────────────┘
                    │                               │
                    ▼                               ▼
         ┌─────────────────┐               ┌─────────────────┐
         │   Embeddings    │               │   LLM Model     │
         │ vietnamese-bi-  │               │  Arcee-VyLinh   │
         │    encoder      │               │    (GGUF)       │
         └─────────────────┘               └─────────────────┘
```

### Luồng Xử Lý Câu Hỏi

1. **Nhận câu hỏi** từ Web UI
2. **Embedding** câu hỏi thành vector
3. **Hybrid Search**: Tìm kiếm song song FAISS (semantic) + BM25 (keyword)
4. **Fusion**: Kết hợp kết quả với tỷ lệ `HYBRID_ALPHA`
5. **Reranking**: BGE-reranker sắp xếp lại theo độ liên quan
6. **Context Building**: Ghép các đoạn văn bản liên quan
7. **LLM Generation**: Sinh câu trả lời dựa trên context
8. **Trả về kết quả** với trích dẫn nguồn

---

## 🛠️ Công Nghệ Sử Dụng

### Core Components
| Thành phần | Công nghệ | Mô tả |
|------------|-----------|-------|
| **Web Framework** | FastAPI | REST API với Swagger docs |
| **LLM Runtime** | llama-cpp-python | Chạy model GGUF trên CPU |
| **Vector Search** | FAISS | Tìm kiếm semantic similarity |
| **Keyword Search** | rank_bm25 | BM25 cho hybrid search |
| **Embeddings** | sentence-transformers | Vietnamese-bi-encoder |
| **Reranker** | FlagEmbedding | BGE-reranker-v2-m3 |

### Các Tính Năng Nâng Cao
- **Hybrid Search**: Kết hợp FAISS (semantic) + BM25 (keyword) với tỷ lệ configurable
- **Reranking**: BGE-reranker-v2-m3 để cải thiện độ chính xác
- **Multi-hop Reasoning**: Đặt câu hỏi theo chuỗi tìm kiếm
- **Knowledge Base Manager**: Quản lý nhiều KB với migration legacy
- **Performance Tracking**: Theo dõi metrics hiệu suất
- **Advanced Logging**: Hot-reload config, step debugging

---

## 🚀 Hướng Dẫn Chạy Dự Án

### Bước 1: Chuẩn Bị Môi Trường

```powershell
# 1. Di chuyển đến thư mục dự án
cd "E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full"

# 2. Kích hoạt virtual environment
.\.venv\Scripts\Activate.ps1

# 3. (Tùy chọn) Kiểm tra và cài đặt packages
python check_and_install_packages.py
```

### Bước 2: Cấu Hình (Tùy chọn)

Chỉnh sửa file `.env`:

```ini
# Models - đường dẫn LLM model
GGUF_PATH=models/model/Arcee-VyLinh.Q4_K_M.gguf

# Runtime - tùy chỉnh theo CPU của bạn
CTX_LEN=16384    # Context length
N_THREADS=8      # Số threads (nên = số cores CPU)
N_GPU_LAYERS=0   # 0 = CPU only

# Server
HOST=127.0.0.1
PORT=8008

# Retrieval settings
HYBRID_ALPHA=0.9   # Tỷ lệ FAISS:BM25 (0.9 = 90% FAISS)
```

### Bước 3: Build Index (Nếu Có Tài Liệu Mới)

```powershell
# Build index cho Knowledge Base mặc định
python index_and_run.py --build-index --kb default

# Build index cho KB cụ thể (ví dụ: chucdanh)
python index_and_run.py --build-index --kb chucdanh
```

> 💡 **Tip**: Đặt tài liệu vào thư mục `data/<kb_name>/` trước khi build index.

### Bước 4: Khởi Động Server

```powershell
# Chạy server
python index_and_run.py

# Hoặc với options
python index_and_run.py --host 127.0.0.1 --port 8008
```

### Bước 5: Truy Cập Giao Diện

Mở trình duyệt và truy cập:

| Giao diện | URL |
|-----------|-----|
| 🏠 **Giao diện chính** | http://127.0.0.1:8008/static/index.html |
| 📖 **API Docs (Swagger)** | http://127.0.0.1:8008/docs |
| 📊 **Logging Dashboard** | http://127.0.0.1:8008/static/logging_dashboard.html |
| 🐛 **Debug Dashboard** | http://127.0.0.1:8008/static/enhanced_debug_dashboard.html |

---

## 📋 Các Lệnh Thông Dụng

| Mục đích | Lệnh |
|----------|------|
| Chạy server | `python index_and_run.py` |
| Build index | `python index_and_run.py --build-index --kb <tên_kb>` |
| Kiểm tra packages | `python check_and_install_packages.py` |
| Debug search | `python debug_hybrid_search.py` |
| Tải model tiếng Việt | `python download_vietnamese_model.py` |

---

## 📂 Quản Lý Knowledge Base

### Cấu Trúc Thư Mục Tài Liệu

```
data/
├── default/          # KB mặc định (hoặc files trực tiếp trong data/)
├── chucdanh/         # KB về chức danh
├── khathi/           # KB về khảo thí
└── daotao/           # KB về đào tạo
```

### Tạo Knowledge Base Mới

1. **Tạo thư mục**: `data/<tên_kb>/`
2. **Copy tài liệu** (TXT, DOC, PDF) vào thư mục
3. **Build index**: 
   ```powershell
   python index_and_run.py --build-index --kb <tên_kb>
   ```

### Định Dạng Tài Liệu Hỗ Trợ
- `.txt` - Text thuần
- `.doc/.docx` - Microsoft Word
- `.pdf` - PDF (sử dụng `tools/pdf_to_txt.py` để chuyển đổi)

---

## ⚙️ Cấu Hình Hệ Thống

### File `.env` (Cấu hình môi trường)

```ini
# Models
GGUF_PATH=models/model/Arcee-VyLinh.Q4_K_M.gguf
EMB_MODEL=vietnamese-bi-encoder
RERANKER_PATH=models/bge-reranker-v2-m3

# Runtime
CTX_LEN=16384        # Context length (có thể giảm nếu thiếu RAM)
N_THREADS=8          # Số CPU threads
N_GPU_LAYERS=0       # 0 = CPU only
N_BATCH=256          # Batch size cho inference

# Server
HOST=127.0.0.1
PORT=8008

# Retrieval
HYBRID_ALPHA=0.9     # 0.9 = 90% FAISS, 10% BM25
BM25_BOOST=0.7       # Boost cho BM25 scores
HYBRID_POOL=60       # Số kết quả trước khi rerank
CHUNK_SIZE=1200      # Kích thước mỗi chunk văn bản

# Mode
STRICT_MODE=1        # Chế độ nghiêm ngặt
```

### File `app_config.json` (Cấu hình ứng dụng)

```json
{
  "version": "2.0",
  "model_settings": {
    "llm_model_path": "models/model/Arcee-VyLinh.Q4_K_M.gguf",
    "embedding_model_path": "models/embedding/vietnamese-bi-encoder",
    "reranker_model_path": "models/bge-reranker-v2-m3",
    "context_length": 16384,
    "threads": 88,
    "hybrid_alpha": 0.9,
    "bm25_boost": 0.7
  },
  "ui_settings": {
    "theme": "dark",
    "force_vietnamese": true,
    "use_hybrid_search": true,
    "use_reranker": true,
    "show_citations": true
  }
}
```

---

## 📊 Models Có Sẵn

### LLM Models (GGUF)
| Model | Kích thước | Ghi chú |
|-------|-----------|---------|
| `Arcee-VyLinh.Q4_K_M.gguf` | ~2GB | ⭐ **Khuyến nghị** - Tối ưu cho tiếng Việt |
| `Arcee-VyLinh.IQ4_XS.gguf` | ~1.9GB | Nhẹ hơn, chất lượng thấp hơn |
| `qwen2.5-1.5b-instruct-q4_k_m.gguf` | ~1.1GB | Model nhỏ, nhanh |

### Embedding & Reranker
| Model | Mục đích |
|-------|----------|
| `vietnamese-bi-encoder` | Embedding tiếng Việt |
| `bge-reranker-v2-m3` | Reranking đa ngôn ngữ |

---

## 🐛 Xử Lý Sự Cố

| Vấn đề | Nguyên nhân | Giải pháp |
|--------|-------------|-----------|
| Server không khởi động | Port 8008 bị chiếm | Đổi port trong `.env` hoặc kill process đang dùng port |
| Model không load được | Đường dẫn sai | Kiểm tra `GGUF_PATH` trong `.env` |
| Thiếu packages | Chưa cài đủ dependencies | Chạy `python check_and_install_packages.py` |
| Out of memory | RAM không đủ | Giảm `CTX_LEN` hoặc dùng model nhỏ hơn |
| Kết quả search chậm | HYBRID_POOL quá lớn | Giảm `HYBRID_POOL` trong `.env` |
| Không tìm thấy tài liệu | Chưa build index | Chạy `python index_and_run.py --build-index --kb <kb>` |

### Lệnh Debug Hữu Ích

```powershell
# Kiểm tra server status
curl http://127.0.0.1:8008/logging/system

# Xem config logging
curl http://127.0.0.1:8008/logging/config

# Liệt kê models
curl http://127.0.0.1:8008/models

# Kiểm tra debug sessions
curl http://127.0.0.1:8008/debug/sessions
```

---

## 📚 API Endpoints

### Endpoints Chính
| Endpoint | Method | Mô tả |
|----------|--------|-------|
| `/ask` | POST | Đặt câu hỏi RAG |
| `/models` | GET | Liệt kê các models |
| `/kbs` | GET | Liệt kê Knowledge Bases |
| `/docs` | GET | Swagger API documentation |

### Ví dụ Gọi API

```python
import requests

response = requests.post("http://127.0.0.1:8008/ask", json={
    "question": "Quy định về điểm học phần là gì?",
    "kb": "default",
    "use_hybrid": True,
    "use_reranker": True
})

print(response.json()["answer"])
```

---

## 📈 Monitoring & Logging

### Bật Debug Logging

```powershell
# Trong PowerShell, set biến môi trường
$env:RAG_LOG = "1"
$env:RAG_LOG_LEVEL = "DEBUG"
$env:RAG_LOG_TO_FILE = "1"
$env:RAG_LOG_FILE = "rag_debug.log"

# Sau đó chạy server
python index_and_run.py
```

### Xem Performance Metrics

```python
# Trong Python hoặc qua API
import requests

# Lấy performance tất cả models
metrics = requests.get("http://127.0.0.1:8008/performance/models")
print(metrics.json())
```

---

## ✅ Kết Luận

Dự án RAG Vietnamese là một hệ thống chatbot hỏi đáp **hoàn chỉnh và chuyên nghiệp** với:

- ✅ Chạy **offline** trên mạng LAN - Bảo mật dữ liệu
- ✅ Không cần GPU (**CPU-only**) - Tiết kiệm chi phí
- ✅ Tối ưu cho **tiếng Việt** - Embedding + LLM tiếng Việt
- ✅ **Hybrid search** (FAISS + BM25) - Kết hợp semantic + keyword
- ✅ **Reranker** BGE-v2 - Cải thiện độ chính xác
- ✅ **Giao diện web** đẹp với dark mode
- ✅ Hệ thống **monitoring và debugging** đầy đủ
- ✅ Quản lý **nhiều Knowledge Base**
- ✅ **API documentation** với Swagger

---

## 📞 Liên Hệ & Hỗ Trợ

**Khoa Kỹ thuật Cơ sở - Học viện Hải Quân Việt Nam**

Nếu gặp vấn đề, hãy:
1. Kiểm tra logs trong `rag_debug.log`
2. Xem debug sessions qua Dashboard
3. Kiểm tra system metrics
4. Tham khảo `ADVANCED_RAG_GUIDE.md` và `QUICK_START_VSCODE.md`

---

*Tài liệu này được tạo tự động bởi hệ thống phân tích dự án.*
