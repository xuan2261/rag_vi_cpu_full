# Chatbot RAG tiếng Việt (CPU-only, offline, LAN)
## Học viện Hải quân Việt Nam

Dự án chạy **hoàn toàn offline**, ưu tiên **tiếng Việt**, **CPU-only**, dùng **llama-cpp-python** (GGUF) + **FAISS** + **Sentence-Transformers**.

---

## Tính năng chính

### Core Features
- **RAG với FAISS in-process** (không cần DB vector server)
- **Hybrid Search**: FAISS (semantic) + BM25 (keyword)
- **BGE Reranker v2**: Tăng độ chính xác kết quả
- **Multi-hop Context**: Truy vấn phức tạp với nhiều bước
- **Multi-DB**: Hỗ trợ nhiều knowledge bases

### UI tiếng Việt
- Giao diện web responsive (dark/light theme)
- **Streaming mode**: Hiển thị real-time response từ LLM
- **Force Vietnamese**: Đảm bảo LLM trả lời tiếng Việt
- Citation với nguồn tài liệu

### Advanced Features (PHASE 1 - Dec 2025)
- **Role-Rank Filtering**: Phân biệt chính xác "Giảng viên chính" vs "Giảng viên cao cấp"
- **Prompt Compliance**: Tự động làm sạch response (loại bỏ meta-text, giới hạn từ)
- **Context Filtering**: Lọc nguồn không liên quan TRƯỚC khi gửi LLM
- **66 Unit Tests**: Coverage cho role-rank, retrieval, compliance

---

## Cấu trúc dự án

```
rag_vi_cpu_full/
├── index_and_run.py          # Main FastAPI server (~4500 lines)
├── system_prompt_vi_v6.txt   # System prompt tiếng Việt (active)
├── static/
│   └── index.html            # Web UI (streaming + non-streaming)
├── utils/
│   ├── legal_utils.py        # Role-rank patterns, legal constants
│   ├── text_utils.py         # Query expansion, normalization
│   └── config_manager.py     # Centralized configuration
├── tests/
│   ├── test_role_rank.py     # 24 tests role-rank detection
│   ├── test_compliance.py    # 22 tests prompt compliance
│   └── test_retrieval.py     # 20 tests retrieval/filtering
├── data/
│   └── <knowledge_base>/     # Tài liệu theo từng KB
├── index/
│   └── <kb>/                 # FAISS index + chunks + BM25
├── models/
│   └── README.md             # Link tải GGUF & embeddings
└── debug/                    # Debug logs và sessions
```

---

## Cài đặt

### 1. Yêu cầu hệ thống
- Python 3.11+
- RAM: 8GB+ (khuyến nghị 16GB)
- CPU: Modern x86_64 (AVX2 support recommended)

### 2. Cài đặt dependencies

```bash
# Clone/unzip project
cd rag_vi_cpu_full

# Tạo virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# hoặc: .venv\Scripts\activate  # Windows

# Cài đặt packages
pip install -r requirements.txt

# Cài llama-cpp-python (CPU)
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

### 3. Tải models

Xem `models/README.md` để tải:
- **LLM**: Gemma-2-9B-It-GGUF hoặc tương đương
- **Embedding**: bkai-foundation-models/vietnamese-bi-encoder
- **Reranker**: BAAI/bge-reranker-v2-m3

### 4. Build index

```bash
# Build index cho knowledge base mặc định
python index_and_run.py --build-index --kb default

# Build cho KB chucdanh (nếu có)
python index_and_run.py --build-index --kb chucdanh
```

### 5. Chạy server

```bash
python index_and_run.py
# Mở: http://127.0.0.1:8008/static/index.html
```

---

## API Endpoints

### POST /ask
Non-streaming RAG query

```json
{
  "question": "Giảng viên chính cần điều kiện gì?",
  "kb": "chucdanh",
  "top_k": 5,
  "force_vietnamese": true,
  "use_hybrid": true,
  "use_reranker": true
}
```

### POST /ask/stream
Streaming RAG query (Server-Sent Events)

```json
{
  "question": "Điều kiện nâng ngạch giảng viên cao cấp?",
  "kb": "chucdanh",
  "top_k": 5,
  "multi_hop": true
}
```

### GET /kbs
Liệt kê knowledge bases có sẵn

### GET /models
Liệt kê models đang load

### POST /switch
Chuyển đổi LLM/Embedding model

---

## Testing

Chạy tests với pytest:

```bash
# Cài pytest (nếu chưa có)
pip install pytest

# Chạy tất cả tests
python -m pytest tests/ -v

# Chạy từng test suite
python -m pytest tests/test_role_rank.py -v      # Role-rank detection
python -m pytest tests/test_compliance.py -v    # Prompt compliance
python -m pytest tests/test_retrieval.py -v     # Retrieval/filtering
```

**Test Coverage:**
- `test_role_rank.py`: 24 tests - Phân biệt cao_cap vs chính
- `test_compliance.py`: 22 tests - Làm sạch response, giữ newlines
- `test_retrieval.py`: 20 tests - Filtering, score adjustment

---

## Configuration

### Environment Variables (.env)

```env
LLM_MODEL_PATH=models/gemma-2-9b-it-Q4_K_M.gguf
EMB_MODEL_PATH=bkai-foundation-models/vietnamese-bi-encoder
RERANKER_MODEL_PATH=BAAI/bge-reranker-v2-m3
DEFAULT_KB=chucdanh
PORT=8008
```

### app_config.json

```json
{
  "llm": {
    "n_ctx": 4096,
    "n_gpu_layers": 0,
    "temperature": 0.1
  },
  "retrieval": {
    "top_k": 5,
    "hybrid_weight_faiss": 0.7,
    "hybrid_weight_bm25": 0.3
  }
}
```

---

## Troubleshooting

### 1. LLM trả lời sai role (cao_cap vs chính)
- Kiểm tra filter log trong console
- Đảm bảo `article_title` trong metadata có đầy đủ tên điều
- Chạy `test_role_rank.py` để verify logic

### 2. Bullet points hiện trên 1 dòng
- Đã fix trong `clean_response_text()` với regex `[^\S\n]+`
- Restart server sau khi cập nhật code

### 3. Streaming không hoạt động
- Kiểm tra checkbox "Streaming" trong UI
- Fallback tự động về non-streaming nếu lỗi
- Check `/ask/stream` endpoint

### 4. Out of memory
- Giảm `n_ctx` trong config
- Sử dụng model GGUF nhỏ hơn (Q4_K_M thay vì Q8)

---

## Development

### Code Structure
- `index_and_run.py`: Main server, RAG pipeline
- `utils/legal_utils.py`: Role-rank patterns, constants
- `utils/text_utils.py`: Text processing utilities
- `utils/config_manager.py`: Configuration management

### Adding New Tests
```python
# tests/test_new_feature.py
import pytest
from utils.legal_utils import some_function

def test_new_feature():
    result = some_function("input")
    assert result == "expected"
```

---

## License

Internal use - Học viện Hải quân Việt Nam

## Version History

- **v6 (Dec 2025)**: PHASE 1 improvements
  - Role-rank filtering
  - Prompt compliance
  - Streaming UI
  - 66 unit tests
  
- **v5**: Hybrid search, Reranker, Multi-hop
- **v4**: Multi-DB support
- **v3**: Basic RAG + Vietnamese UI
