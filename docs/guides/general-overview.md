# 🚀 HỆ THỐNG RAG TIẾNG VIỆT - TÀI LIỆU KỸ THUẬT CHI TIẾT

<div align="center">

**Hệ thống Retrieval-Augmented Generation cho Tiếng Việt**  
**Chạy hoàn toàn trên CPU - Offline - Production Ready**

_Khoa Kỹ thuật Cơ sở - Học viện Hải quân Việt Nam_

---

**Phiên bản 2.0** | **Cập nhật: 19/12/2025**

</div>

---

# PHẦN A: TỔNG QUAN HỆ THỐNG

## 1. Giới Thiệu Chung

### 1.1 Mục đích

Hệ thống RAG (Retrieval-Augmented Generation) tiếng Việt được phát triển nhằm:

- **Hỗ trợ hỏi đáp thông minh** dựa trên tài liệu nội bộ
- **Chạy hoàn toàn offline** trên CPU, không cần GPU hay kết nối internet
- **Bảo mật dữ liệu** - mọi thông tin được xử lý local
- **Dễ triển khai** tại các đơn vị có hạ tầng hạn chế

### 1.2 Đối tượng sử dụng

| Đối tượng           | Mục đích sử dụng                          |
| ------------------- | ----------------------------------------- |
| Cán bộ, giảng viên  | Tra cứu quy định, văn bản pháp quy        |
| Sinh viên, học viên | Hỏi đáp về nội quy, quy chế đào tạo       |
| Quản trị viên       | Quản lý knowledge base, theo dõi thống kê |
| Developers          | Tích hợp API vào ứng dụng khác            |

### 1.3 Tính năng chính

#### 🔍 Tìm kiếm thông minh (Hybrid Search)

- **FAISS Vector Search**: Tìm kiếm theo ngữ nghĩa (semantic)
- **BM25 Keyword Search**: Tìm kiếm theo từ khóa chính xác
- **Hybrid Fusion**: Kết hợp cả 2 với trọng số có thể điều chỉnh
- **Configurable**: Alpha = 0.9 (90% FAISS, 10% BM25)

#### 📊 Reranking

- **Model**: FlagEmbedding BGE-Reranker-v2-m3
- **Threshold**: Lọc kết quả dưới 15% relevance score
- **Purpose**: Sắp xếp lại kết quả theo mức độ liên quan thực sự

#### 💬 Multi-hop Reasoning

- **Query Decomposition**: Tách câu hỏi phức tạp thành sub-queries
- **Context Aggregation**: Tổng hợp thông tin từ nhiều nguồn
- **Answer Synthesis**: Tạo câu trả lời tổng hợp

#### 📚 Multi Knowledge Base

- **Tạo nhiều KB** cho các lĩnh vực khác nhau
- **Quản lý riêng biệt** từng KB
- **Chuyển đổi linh hoạt** khi hỏi đáp

#### 🔄 Response Streaming

- **Server-Sent Events (SSE)**: Trả về từng token
- **Real-time display**: Người dùng thấy câu trả lời ngay
- **Better UX**: Không cần chờ hoàn thành

#### 💾 Conversation Memory

- **Session-based**: Mỗi user một session riêng
- **Context window**: Nhớ N exchanges gần nhất
- **Persistent**: Lưu vào file JSON

#### 📈 Analytics Dashboard

- **Query tracking**: Ghi lại mọi truy vấn
- **Time series**: Biểu đồ theo thời gian
- **Popular words**: Từ khóa hay được hỏi
- **Response times**: Phân tích hiệu suất

---

## 2. Kiến Trúc Hệ Thống

### 2.1 Sơ đồ kiến trúc tổng quan

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              CLIENT LAYER                                │
├─────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  Web Browser │  │  REST Client │  │   cURL/API   │  │  Mobile App  │ │
│  │   (Chat UI)  │  │  (Postman)   │  │   Testing    │  │   (Future)   │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘ │
│         │                  │                  │                 │        │
│         └──────────────────┴──────────────────┴─────────────────┘        │
│                                     │                                    │
└─────────────────────────────────────┼────────────────────────────────────┘
                                      │ HTTP/HTTPS
                                      ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                              SERVER LAYER                                │
├─────────────────────────────────────────────────────────────────────────┤
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │                         FastAPI Server                              │ │
│  │                       (index_and_run.py)                            │ │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌────────────┐ │ │
│  │  │  /ask       │  │  /ask/stream│  │  /kbs       │  │ /analytics │ │ │
│  │  │  Endpoint   │  │  Endpoint   │  │  Endpoint   │  │ Endpoint   │ │ │
│  │  └──────┬──────┘  └──────┬──────┘  └─────────────┘  └────────────┘ │ │
│  │         │                │                                          │ │
│  │         └────────────────┴───────────────────┐                      │ │
│  │                                              │                      │ │
│  │  ┌───────────────────────────────────────────┴────────────────────┐ │ │
│  │  │                       RAG PIPELINE                              │ │ │
│  │  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │ │ │
│  │  │  │   Query     │  │   Hybrid    │  │  Reranking  │             │ │ │
│  │  │  │  Expansion  │──▶│   Search    │──▶│   (BGE)     │             │ │ │
│  │  │  └─────────────┘  └─────────────┘  └──────┬──────┘             │ │ │
│  │  │                                           │                     │ │ │
│  │  │  ┌─────────────┐  ┌─────────────┐  ┌──────▼──────┐             │ │ │
│  │  │  │   Answer    │◀──│     LLM     │◀──│  Context    │             │ │ │
│  │  │  │  Formatting │  │  Generation │  │  Building   │             │ │ │
│  │  │  └─────────────┘  └─────────────┘  └─────────────┘             │ │ │
│  │  └────────────────────────────────────────────────────────────────┘ │ │
│  └────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                              MODEL LAYER                                 │
├─────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐      │
│  │     LLM Model    │  │  Embedding Model │  │  Reranker Model  │      │
│  │   (GGUF Format)  │  │ (SentenceTransf) │  │  (FlagEmbedding) │      │
│  │                  │  │                  │  │                  │      │
│  │  qwen2.5-3b-     │  │  vietnamese-     │  │  bge-reranker-   │      │
│  │  instruct.Q4_K_M │  │  bi-encoder      │  │  v2-m3           │      │
│  │                  │  │                  │  │                  │      │
│  │  ~2.5 GB RAM     │  │  ~500 MB RAM     │  │  ~1 GB RAM       │      │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘      │
└─────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                              DATA LAYER                                  │
├─────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐      │
│  │   FAISS Index    │  │    BM25 Index    │  │    Metadata      │      │
│  │   (Vector DB)    │  │   (Keyword DB)   │  │    (JSON)        │      │
│  │                  │  │                  │  │                  │      │
│  │  regulations_    │  │  bm25_xxx.pkl    │  │  meta_xxx.json   │      │
│  │  xxx.faiss       │  │                  │  │                  │      │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘      │
│                                                                         │
│  ┌──────────────────────────────────────────────────────────────┐      │
│  │                    Source Documents                           │      │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐          │      │
│  │  │  .txt   │  │  .pdf   │  │  .docx  │  │  .md    │          │      │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘          │      │
│  └──────────────────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Luồng xử lý truy vấn (Query Flow)

```
┌─────────────┐
│ User Input  │ "Điều kiện để được xét giảng viên chính là gì?"
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────────────────────────────────┐
│ 1. QUERY PREPROCESSING                                          │
│    ├── Normalize text (bỏ khoảng trắng thừa, ký tự đặc biệt)   │
│    ├── Detect intent (dieu_kien, ngoai_ngu, quy_trinh, ...)    │
│    ├── Detect role (giang_vien, nghien_cuu, ky_su)             │
│    └── Query expansion (thêm từ đồng nghĩa, legal terms)       │
└──────┬──────────────────────────────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────────────────────────────┐
│ 2. HYBRID SEARCH                                                 │
│    ├── FAISS Vector Search                                       │
│    │   ├── Encode query → 768-dim vector                        │
│    │   ├── Search top-60 candidates                             │
│    │   └── Return similarity scores                             │
│    │                                                             │
│    ├── BM25 Keyword Search                                       │
│    │   ├── Tokenize query                                       │
│    │   ├── Calculate TF-IDF scores                              │
│    │   └── Return top-60 candidates                             │
│    │                                                             │
│    └── Score Fusion                                              │
│        ├── Normalize scores (min-max)                           │
│        ├── Combine: 0.9*FAISS + 0.1*BM25                        │
│        └── Post-filter by detected role                         │
└──────┬──────────────────────────────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────────────────────────────┐
│ 3. RERANKING                                                     │
│    ├── Create (query, passage) pairs                            │
│    ├── Compute cross-encoder scores                             │
│    ├── Filter by threshold (min_score = 0.15)                   │
│    ├── Sort by relevance                                        │
│    └── Return top-K results (default K=5)                       │
└──────┬──────────────────────────────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────────────────────────────┐
│ 4. CONTEXT BUILDING                                              │
│    ├── Concatenate passages with sources                        │
│    ├── Apply "Lost in the Middle" reordering                    │
│    │   (best → rest → second best)                              │
│    ├── Truncate to max context length                           │
│    └── Format with citations                                    │
└──────┬──────────────────────────────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────────────────────────────┐
│ 5. LLM GENERATION                                                │
│    ├── Build prompt with system instructions                    │
│    ├── Include context and question                             │
│    ├── Generate answer (streaming or batch)                     │
│    └── Post-process formatting                                  │
└──────┬──────────────────────────────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────────────────────────────┐
│ 6. RESPONSE                                                      │
│    ├── Answer text                                               │
│    ├── Source citations                                         │
│    ├── Confidence scores                                        │
│    └── Metadata (timing, chunks used, etc.)                     │
└─────────────────────────────────────────────────────────────────┘
```

### 2.3 Cấu trúc thư mục chi tiết

```
rag_vi_cpu_full/
│
├── 📄 index_and_run.py          # [4343 lines] Server chính, RAG pipeline
│   ├── FastAPI app initialization
│   ├── Model loading (LLM, Embedding, Reranker)
│   ├── Document chunking functions
│   ├── Hybrid search implementation
│   ├── Reranking logic
│   ├── Multi-hop reasoning
│   ├── All API endpoints
│   └── Server startup
│
├── 📄 app_config.py             # Quản lý cấu hình ứng dụng
│   ├── AppConfig dataclass
│   ├── Load/Save JSON config
│   ├── Model settings
│   └── UI settings
│
├── 📄 kb_manager.py             # Quản lý Knowledge Bases
│   ├── Create/Delete KB
│   ├── Migration legacy → new structure
│   ├── KB metadata management
│   └── Consistency checking
│
├── 📄 rag_logger.py             # Hệ thống logging nâng cao
│   ├── Multi-level logging
│   ├── Performance timing
│   ├── Metrics tracking
│   └── Hot-reloadable config
│
├── 📄 rag_debugger.py           # Debug và tracing
│   ├── Breakpoint system
│   ├── Trace recording
│   ├── Performance analysis
│   └── Error tracking
│
├── 📄 model_performance_tracker.py  # Theo dõi hiệu suất model
│
├── 📁 Modules nâng cao (Enhanced Features)
│   │
│   ├── 📄 streaming_handler.py      # [262 lines]
│   │   ├── StreamingCallbackHandler
│   │   ├── StreamingSession dataclass
│   │   ├── StreamingManager
│   │   └── SSE generators
│   │
│   ├── 📄 streaming_llama.py        # [230 lines]
│   │   ├── create_llama_cpp_streaming_generator()
│   │   ├── stream_rag_response()
│   │   ├── build_context_from_chunks()
│   │   └── create_streaming_endpoint()
│   │
│   ├── 📄 conversation_memory.py    # [487 lines]
│   │   ├── Message dataclass
│   │   ├── ConversationSession dataclass
│   │   ├── ConversationMemory (sliding window)
│   │   ├── ConversationManager (multi-session)
│   │   └── Persistence (JSON files)
│   │
│   ├── 📄 analytics.py              # [464 lines]
│   │   ├── QueryRecord dataclass
│   │   ├── QueryAnalytics class
│   │   │   ├── add_query()
│   │   │   ├── get_overview_stats()
│   │   │   ├── get_time_series()
│   │   │   ├── get_kb_stats()
│   │   │   ├── get_popular_words()
│   │   │   ├── get_response_time_distribution()
│   │   │   └── export_to_csv()
│   │   └── Global instance management
│   │
│   ├── 📄 deduplication.py          # [360 lines]
│   │   ├── TextNormalizer
│   │   ├── DocumentDeduplicator
│   │   │   ├── deduplicate_exact() - Hash-based
│   │   │   └── deduplicate_fuzzy() - MinHash LSH
│   │   └── Helper functions
│   │
│   ├── 📄 batch_processor.py        # [320 lines]
│   │   ├── BatchResult dataclass
│   │   ├── ProgressTracker
│   │   ├── BatchProcessor
│   │   │   ├── process_sequential()
│   │   │   ├── process_batched()
│   │   │   ├── process_parallel()
│   │   │   └── process_with_generator()
│   │   └── Helper functions
│   │
│   ├── 📄 metadata_enhancer.py      # [320 lines]
│   │   ├── DocumentStats dataclass
│   │   ├── TextAnalyzer
│   │   ├── MetadataEnhancer
│   │   │   ├── enhance_document()
│   │   │   └── enhance_chunks()
│   │   └── Helper functions
│   │
│   ├── 📄 enhanced_features.py      # [400 lines]
│   │   ├── Request/Response models
│   │   ├── register_enhanced_endpoints()
│   │   └── Helper functions
│   │
│   └── 📄 server_integration.py     # [360 lines]
│       ├── integrate_enhanced_features()
│       ├── Analytics endpoints (8)
│       ├── Conversation endpoints (5)
│       ├── Streaming endpoint
│       └── Dashboard route
│
├── 📁 static/                       # Frontend files
│   ├── 📄 index.html               # [2957 lines] Chat UI
│   │   ├── Dark/Light themes
│   │   ├── Chat interface
│   │   ├── Settings panel
│   │   ├── KB management
│   │   └── Model selection
│   │
│   └── 📄 analytics.html           # [500 lines] Dashboard
│       ├── Stats cards
│       ├── Time series chart
│       ├── Response time chart
│       ├── KB distribution chart
│       ├── Popular words cloud
│       └── Recent queries table
│
├── 📁 models/                       # AI Models
│   ├── 📁 model/                   # LLM GGUF files
│   │   └── qwen2.5-3b-instruct.Q4_K_M.gguf  # ~2.5 GB
│   │
│   ├── 📁 embedding/               # Embedding models
│   │   └── vietnamese-bi-encoder/   # ~500 MB
│   │       ├── config.json
│   │       ├── pytorch_model.bin
│   │       └── tokenizer files
│   │
│   └── 📁 bge-reranker-v2-m3/      # Reranker model
│       └── ~1 GB
│
├── 📁 data/                         # Source documents
│   └── 📁 [kb_name]/               # Thư mục cho từng KB
│       ├── document1.txt
│       ├── document2.pdf
│       └── document3.docx
│
├── 📁 index/                        # FAISS indexes
│   └── 📁 [kb_name]/               # Thư mục cho từng KB (v2.0)
│       ├── regulations_xxx.faiss
│       ├── meta_xxx.json
│       ├── bm25_xxx.pkl
│       └── kb_metadata.json
│
├── 📁 logs/                         # Log files
│   └── rag_YYYYMMDD.log
│
├── 📁 conversation_history/         # Saved conversations
│   └── session_xxx.json
│
├── 📄 .env                          # Environment variables
├── 📄 app_config.json               # Application config
├── 📄 system_prompt_vi.txt          # System prompt tiếng Việt
├── 📄 query_analytics.json          # Analytics data
├── 📄 requirements.txt              # Python dependencies
└── 📄 README.md                     # Quick start guide
```

---

# PHẦN B: CÀI ĐẶT VÀ CẤU HÌNH

## 3. Yêu Cầu Hệ Thống

### 3.1 Phần cứng

| Thành phần  | Tối thiểu        | Đề xuất   | Tối ưu      |
| ----------- | ---------------- | --------- | ----------- |
| **CPU**     | 4 cores (x86_64) | 8 cores   | 16+ cores   |
| **RAM**     | 8 GB             | 16 GB     | 32 GB       |
| **Storage** | 10 GB SSD        | 20 GB SSD | 50+ GB NVMe |
| **GPU**     | Không cần        | Không cần | Không cần   |

### 3.2 Phần mềm

| Phần mềm       | Phiên bản                               | Ghi chú            |
| -------------- | --------------------------------------- | ------------------ |
| **OS**         | Windows 10/11, Ubuntu 20.04+, macOS 11+ | 64-bit required    |
| **Python**     | 3.9 - 3.11                              | 3.10 recommended   |
| **pip**        | 21.0+                                   | Latest recommended |
| **Visual C++** | 2019+                                   | Windows only       |

### 3.3 RAM Usage Breakdown

```
┌─────────────────────────────────────────────────────────────┐
│                     MEMORY USAGE (~6-8 GB)                  │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  LLM Model (Q4_K_M)             ████████████    2.5 GB     │
│  Embedding Model                 ███             0.5 GB     │
│  Reranker Model                  ████            1.0 GB     │
│  FAISS Index (per 10K chunks)    █              0.2 GB      │
│  BM25 Index                      ░              0.1 GB      │
│  FastAPI + Python overhead       ██             0.5 GB     │
│  LLM Context (16K tokens)        ████           1.0 GB     │
│                                                             │
│  TOTAL                           ████████████████  ~6 GB    │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. Cài Đặt Chi Tiết

### 4.1 Windows

```powershell
# 1. Mở PowerShell as Administrator

# 2. Kiểm tra Python
python --version
# Nếu chưa có, cài từ https://python.org

# 3. Clone/Download project
cd C:\Projects
# Giải nén hoặc clone project vào thư mục này

# 4. Di chuyển vào project
cd rag_vi_cpu_full

# 5. Tạo virtual environment
python -m venv venv

# 6. Kích hoạt virtual environment
.venv\Scripts\Activate.ps1

# 7. Upgrade pip
python -m pip install --upgrade pip

# 8. Cài đặt dependencies
pip install -r requirements.txt

# 9. Nếu gặp lỗi llama-cpp-python, cài riêng:
pip install llama-cpp-python --force-reinstall --no-cache-dir
```

### 4.2 Linux (Ubuntu/Debian)

```bash
# 1. Update system
sudo apt update && sudo apt upgrade -y

# 2. Cài đặt Python và dependencies hệ thống
sudo apt install python3.10 python3.10-venv python3-pip build-essential

# 3. Clone/Download project
cd ~/projects
# git clone hoặc download và giải nén

# 4. Di chuyển vào project
cd rag_vi_cpu_full

# 5. Tạo virtual environment
python3.10 -m venv venv

# 6. Kích hoạt virtual environment
source venv/bin/activate

# 7. Upgrade pip
pip install --upgrade pip

# 8. Cài đặt dependencies
pip install -r requirements.txt
```

### 4.3 macOS

```bash
# 1. Cài Homebrew nếu chưa có
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 2. Cài Python
brew install python@3.10

# 3. Clone project
cd ~/projects
# git clone hoặc download

# 4. Di chuyển vào project
cd rag_vi_cpu_full

# 5. Tạo virtual environment
python3.10 -m venv venv

# 6. Kích hoạt
source venv/bin/activate

# 7. Cài đặt
pip install --upgrade pip
pip install -r requirements.txt
```

### 4.4 Download Models

#### LLM Model (Bắt buộc)

```bash
# Option 1: Download trực tiếp
# Từ Hugging Face: https://huggingface.co/bartowski/qwen2.5-3b-instruct-GGUF
# Download file: qwen2.5-3b-instruct-Q4_K_M.gguf

# Đặt vào thư mục:
mkdir -p models/model
mv qwen2.5-3b-instruct-Q4_K_M.gguf models/model/
```

#### Embedding Model (Bắt buộc)

```bash
# Clone từ Hugging Face
cd models/embedding
git lfs install
git clone https://huggingface.co/bkai-foundation-models/vietnamese-bi-encoder

# Hoặc download manual và giải nén
```

#### Reranker Model (Khuyến nghị)

```bash
# Clone từ Hugging Face
cd models
git lfs install
git clone https://huggingface.co/BAAI/bge-reranker-v2-m3
```

---

## 5. Cấu Hình Chi Tiết

### 5.1 File .env

```ini
# =============================================================================
#                           CẤU HÌNH HỆ THỐNG RAG
# =============================================================================

# -----------------------------------------------------------------------------
# MODEL PATHS - Đường dẫn đến các models
# -----------------------------------------------------------------------------

# LLM Model (GGUF format)
# Recommendation: Q4_K_M cho balance giữa chất lượng và tốc độ
GGUF_PATH=models/model/qwen2.5-3b-instruct.Q4_K_M.gguf

# Embedding Model (SentenceTransformer format)
# vietnamese-bi-encoder được train trên dữ liệu tiếng Việt
EMB_MODEL=models/embedding/vietnamese-bi-encoder

# Reranker Model (FlagEmbedding)
# bge-reranker-v2-m3 hỗ trợ multilingual
RERANKER_PATH=models/bge-reranker-v2-m3

# -----------------------------------------------------------------------------
# LLM PARAMETERS - Tham số cho LLM
# -----------------------------------------------------------------------------

# Context Length - Độ dài context tối đa
# Lớn hơn = nhiều thông tin hơn nhưng tốn RAM hơn
# Giá trị: 2048, 4096, 8192, 16384, 32768
CTX_LEN=16384

# GPU Layers - Số layers chạy trên GPU
# 0 = CPU only (recommended cho máy không có GPU)
# -1 = tất cả layers trên GPU
N_GPU_LAYERS=0

# CPU Threads - Số threads cho CPU inference
# Recommendation: số physical cores (không phải logical)
N_THREADS=8

# -----------------------------------------------------------------------------
# SERVER SETTINGS - Cấu hình server
# -----------------------------------------------------------------------------

# Host address
# 0.0.0.0 = cho phép truy cập từ bên ngoài
# 127.0.0.1 = chỉ localhost
HOST=0.0.0.0

# Port
PORT=8000

# -----------------------------------------------------------------------------
# SEARCH PARAMETERS - Tham số tìm kiếm
# -----------------------------------------------------------------------------

# Hybrid Alpha - Trọng số FAISS vs BM25
# 1.0 = 100% FAISS (semantic)
# 0.0 = 100% BM25 (keyword)
# 0.9 = 90% FAISS + 10% BM25 (recommended cho văn bản pháp quy)
HYBRID_ALPHA=0.9

# BM25 Boost - Hệ số tăng cường cho BM25
# Cao hơn = từ khóa quan trọng hơn
BM25_BOOST=0.7

# Hybrid Pool - Số candidates từ mỗi search method
HYBRID_POOL=60

# Chunk Size - Kích thước chunk khi chia tài liệu
# 800-1200 là tốt cho văn bản tiếng Việt
CHUNK_SIZE=1200

# Top K - Số kết quả mặc định trả về
TOP_K_DEFAULT=5
```

### 5.2 File app_config.json

```json
{
  "theme": "dark",
  "language": "vi",
  "default_kb": "default",

  "model_settings": {
    "llm_model_path": "models/model/qwen2.5-3b-instruct.Q4_K_M.gguf",
    "embedding_model_path": "models/embedding/vietnamese-bi-encoder",
    "context_length": 16384,
    "temperature": 0.7,
    "max_tokens": 2048
  },

  "search_settings": {
    "use_hybrid_search": true,
    "use_reranker": true,
    "use_multi_hop": false,
    "top_k": 5,
    "rerank_top_k": 10
  },

  "ui_settings": {
    "show_sources": true,
    "show_timing": true,
    "show_debug_info": false,
    "auto_scroll": true
  }
}
```

### 5.3 File system_prompt_vi.txt

```text
Bạn là trợ lý AI chuyên trả lời câu hỏi dựa trên tài liệu được cung cấp.

NGUYÊN TẮC QUAN TRỌNG:
1. CHỈ trả lời dựa trên thông tin từ tài liệu được cung cấp
2. Nếu thông tin không có trong tài liệu, nói rõ "Không tìm thấy thông tin"
3. LUÔN trích dẫn nguồn (tên văn bản, điều khoản) khi trả lời
4. Sử dụng tiếng Việt chuẩn, rõ ràng, dễ hiểu
5. Format câu trả lời với bullet points khi liệt kê

ĐỊNH DẠNG TRẢ LỜI:
- Nêu câu trả lời tổng quát trước
- Liệt kê chi tiết với bullet points
- Trích dẫn nguồn: [Tên văn bản, Điều X]
- Kết luận ngắn gọn nếu cần
```

---

# PHẦN C: SỬ DỤNG HỆ THỐNG

## 6. Khởi Động Và Vận Hành

### 6.1 Các lệnh khởi động

```bash
# Kích hoạt virtual environment trước
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# =============================================
# KHỞI ĐỘNG SERVER
# =============================================

# Cách 1: Mặc định (với pre-load models)
python index_and_run.py
# Output: Starting Uvicorn server on 0.0.0.0:8000

# Cách 2: Không pre-load (khởi động nhanh, load khi cần)
python index_and_run.py --no-preload

# Cách 3: Custom host/port
python index_and_run.py --host 127.0.0.1 --port 9000

# =============================================
# BUILD INDEX
# =============================================

# Build default KB
python index_and_run.py --build-index

# Build KB cụ thể
python index_and_run.py --build-index --kb quy_dinh_2024

# =============================================
# KẾT HỢP
# =============================================

# Build index rồi chạy server
python index_and_run.py --build-index --kb default
# Sau đó chạy tiếp:
python index_and_run.py
```

### 6.2 Truy cập giao diện

| URL                               | Mô tả                     |
| --------------------------------- | ------------------------- |
| `http://localhost:8000`           | Giao diện Chat chính      |
| `http://localhost:8000/analytics` | Dashboard thống kê        |
| `http://localhost:8000/docs`      | Swagger API Documentation |
| `http://localhost:8000/redoc`     | ReDoc API Documentation   |

### 6.3 Quản lý Knowledge Base

#### Tạo KB mới

1. **Tạo thư mục cho documents**:

   ```bash
   mkdir -p data/noi_quy_2024
   ```

2. **Copy documents vào thư mục**:

   ```bash
   cp /path/to/documents/*.pdf data/noi_quy_2024/
   cp /path/to/documents/*.docx data/noi_quy_2024/
   ```

3. **Build index**:

   ```bash
   python index_and_run.py --build-index --kb noi_quy_2024
   ```

4. **Sử dụng KB trong UI**:
   - Mở giao diện web
   - Chọn KB từ dropdown trong Settings

#### File formats được hỗ trợ

| Format     | Extension | Ghi chú              |
| ---------- | --------- | -------------------- |
| Plain Text | `.txt`    | UTF-8 encoding       |
| PDF        | `.pdf`    | Text-based PDFs      |
| Word       | `.docx`   | Microsoft Word 2007+ |
| Markdown   | `.md`     | CommonMark           |

---

## 7. API Reference Chi Tiết

### 7.1 Core APIs

#### POST /ask - Hỏi đáp

```http
POST /ask
Content-Type: application/json

{
  "question": "Điều kiện để xét giảng viên chính là gì?",
  "kb": "default",
  "top_k": 5,
  "use_hybrid": true,
  "use_reranker": true,
  "use_multihop": false
}
```

**Response:**

```json
{
  "ok": true,
  "answer": "Theo Nghị định 115/2020/NĐ-CP, điều kiện xét giảng viên chính...",
  "sources": [
    {
      "source": "nghi_dinh_115.pdf",
      "text": "Điều 5. Tiêu chuẩn giảng viên chính...",
      "relevance_score": 0.92
    }
  ],
  "timing": {
    "retrieval": 0.45,
    "reranking": 0.23,
    "generation": 2.15,
    "total": 2.83
  }
}
```

#### POST /ask/stream - Hỏi đáp streaming

```http
POST /ask/stream
Content-Type: application/json
Accept: text/event-stream

{
  "question": "Quy trình xét nâng ngạch?",
  "kb": "default",
  "max_tokens": 512,
  "temperature": 0.7
}
```

**Response (SSE format):**

```
data: {"token": "Theo"}

data: {"token": " quy"}

data: {"token": " định"}

...

data: {"done": true, "stats": {"total_tokens": 150, "duration": 3.2}}
```

### 7.2 Knowledge Base APIs

#### GET /kbs - Danh sách KB

```http
GET /kbs
```

**Response:**

```json
{
  "kbs": ["default", "quy_dinh_2024", "noi_quy"],
  "kbs_info": [
    {
      "name": "default",
      "display_name": "Mặc định",
      "has_index": true,
      "document_count": 15,
      "total_chunks": 342
    }
  ]
}
```

#### POST /build-index - Build index

```http
POST /build-index?kb=default
```

**Response:**

```json
{
  "ok": true,
  "kb": "default",
  "chunks": 342,
  "kb_info": {
    "total_chunks": 342,
    "embedding_model": "vietnamese-bi-encoder",
    "updated_at": "2025-12-19T10:30:00"
  }
}
```

### 7.3 Analytics APIs

#### GET /api/analytics/overview

```http
GET /api/analytics/overview
```

**Response:**

```json
{
  "ok": true,
  "stats": {
    "total_queries": 1523,
    "avg_response_time": 2.45,
    "min_response_time": 0.89,
    "max_response_time": 8.23,
    "avg_sources": 4.2,
    "queries_today": 47,
    "queries_this_week": 312
  }
}
```

#### GET /api/analytics/timeseries

```http
GET /api/analytics/timeseries?period=day&limit=14
```

**Response:**

```json
{
  "ok": true,
  "data": [
    {"period": "2025-12-05", "count": 45, "avg_response_time": 2.3},
    {"period": "2025-12-06", "count": 52, "avg_response_time": 2.1},
    ...
  ]
}
```

### 7.4 Conversation APIs

#### GET /api/conversations

```http
GET /api/conversations?limit=10
```

**Response:**

```json
{
  "ok": true,
  "sessions": [
    {
      "session_id": "abc123",
      "title": "Hỏi về điều kiện giảng viên...",
      "created_at": "2025-12-19T09:00:00",
      "message_count": 6
    }
  ]
}
```

---

## 8. Tính Năng Nâng Cao

### 8.1 Kích hoạt Enhanced Features

Thêm code sau vào file `index_and_run.py`, ngay trước dòng `if __name__ == "__main__":`:

```python
# =============================================
# ENHANCED FEATURES INTEGRATION
# =============================================
# Uncomment dòng sau để kích hoạt tất cả tính năng mới

from server_integration import integrate_enhanced_features
integrate_enhanced_features(app)

# Sau khi kích hoạt, các endpoints sau sẽ có sẵn:
# - POST /ask/stream        (Streaming RAG)
# - GET  /analytics         (Dashboard HTML)
# - GET  /api/analytics/*   (8 endpoints)
# - GET  /api/conversations/* (5 endpoints)
# - GET  /api/enhanced/status
```

### 8.2 Sử dụng từng module riêng

#### Analytics

```python
from analytics import get_analytics, track_query

# Lấy analytics instance
analytics = get_analytics()

# Track một query
track_query(
    question="Điều kiện giảng viên?",
    kb="default",
    response_time=2.5,
    num_sources=3,
    answer_length=500
)

# Lấy thống kê
stats = analytics.get_overview_stats()
print(f"Tổng queries: {stats['total_queries']}")
print(f"Thời gian TB: {stats['avg_response_time']:.2f}s")
```

#### Conversation Memory

```python
from conversation_memory import get_conversation_manager

manager = get_conversation_manager()

# Tạo session và thêm exchange
manager.add_exchange(
    session_id="user_001",
    question="Điều kiện giảng viên chính?",
    answer="Theo quy định, cần có trình độ tiến sĩ..."
)

# Lấy context để đưa vào prompt
context = manager.get_context("user_001")
print(context)
# Output:
# === LỊCH SỬ HỘI THOẠI ===
# Người dùng: Điều kiện giảng viên chính?
# Trợ lý: Theo quy định, cần có trình độ tiến sĩ...
# === HẾT LỊCH SỬ ===
```

#### Deduplication

```python
from deduplication import deduplicate_chunks

# Trong quá trình build index
chunks = [...]  # List các chunks

# Loại bỏ duplicates
unique_chunks, result = deduplicate_chunks(
    chunks,
    method='fuzzy',  # 'exact' hoặc 'fuzzy'
    threshold=0.95
)

print(f"Original: {result.total_items}")
print(f"Unique: {result.total_items - result.duplicates_removed}")
print(f"Removed: {result.duplicates_removed}")
```

---

## 9. Troubleshooting

### 9.1 Lỗi khởi động

#### Lỗi: "Module not found"

```
ModuleNotFoundError: No module named 'xxx'
```

**Giải pháp:**

```bash
pip install xxx
# Hoặc cài lại tất cả
pip install -r requirements.txt --force-reinstall
```

#### Lỗi: llama-cpp-python

```
Error building wheel for llama-cpp-python
```

**Giải pháp Windows:**

```bash
pip install cmake
pip install llama-cpp-python --force-reinstall --no-cache-dir
```

**Giải pháp Linux:**

```bash
sudo apt install cmake build-essential
pip install llama-cpp-python --force-reinstall
```

### 9.2 Lỗi runtime

#### Lỗi: Out of Memory

```
MemoryError / Killed / Process killed
```

**Giải pháp:**

1. Giảm `CTX_LEN` trong `.env` (8192 → 4096)
2. Sử dụng model nhỏ hơn (Q4_K_M → Q4_K_S)
3. Tắt các ứng dụng khác

#### Lỗi: KB không có index

```
RuntimeError: KB 'xxx' chưa có chỉ mục
```

**Giải pháp:**

```bash
python index_and_run.py --build-index --kb xxx
```

### 9.3 Performance tuning

```ini
# Cho CPU mạnh (8+ cores)
N_THREADS=12
CTX_LEN=16384
HYBRID_POOL=80

# Cho CPU yếu (4 cores)
N_THREADS=4
CTX_LEN=8192
HYBRID_POOL=40

# Cho RAM thấp (8GB)
CTX_LEN=4096
# + Sử dụng Q4_K_S model
```

---

## 10. Bảo Mật

### 10.1 Khuyến nghị

- **Network**: Chỉ expose port cần thiết, sử dụng firewall
- **Authentication**: Tích hợp OAuth2/JWT cho production
- **Data**: Mã hóa dữ liệu nhạy cảm
- **Logs**: Không log thông tin cá nhân

### 10.2 Production deployment

```bash
# Sử dụng reverse proxy (nginx)
# File: /etc/nginx/sites-available/rag

server {
    listen 80;
    server_name rag.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

---

<div align="center">

---

**Phát triển bởi Khoa Kỹ thuật Cơ sở - Học viện Hải quân Việt Nam**

_Phiên bản 2.0 | Cập nhật: 19/12/2025_

_Tài liệu này được tạo tự động và có thể được cập nhật._

---

</div>
