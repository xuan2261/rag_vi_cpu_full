# 🚀 Quick Start: VSCode + Virtual Environment cho RAG System

## ⚡ Bắt đầu nhanh (5 phút)

### Bước 1: Mở project trong VSCode
```bash
# Mở VSCode trong thư mục project
code .
```

### Bước 2: Chọn Python Interpreter
1. **Nhấn `Ctrl+Shift+P`**
2. **Gõ "Python: Select Interpreter"**
3. **Chọn**: `.venv\Scripts\python.exe`

### Bước 3: Kiểm tra và cài đặt packages
```bash
# Trong terminal VSCode (sẽ tự động activate .venv):
python scripts/check_and_install_packages.py
```

### Bước 4: Test debug
1. **Nhấn `F5`** hoặc **Run and Debug**
2. **Chọn "🚀 RAG Server Debug"**
3. **Đặt breakpoint** tại dòng 858 trong `index_and_run.py`

---

## 🎯 Các tác vụ thường dùng

### Debug RAG Functions
```bash
# Chạy interactive debug tool
python debug_hybrid_search.py

# Trong debug tool:
debug> env          # Kiểm tra môi trường
debug> models       # Test load models
debug> search học phần không đạt    # Test hybrid search
```

### Sử dụng VSCode Tasks
- **`Ctrl+Shift+P`** → **"Tasks: Run Task"**
- Chọn task cần chạy:
  - 🔧 Check and Install Packages
  - 🚀 Start RAG Server  
  - 🔨 Build Index
  - 🧪 Run RAG Tests

### Debug Configurations có sẵn
- **🚀 RAG Server Debug** - Debug FastAPI server
- **🔨 Build Index Debug** - Debug quá trình build index
- **🧪 Test RAG Functions** - Debug test functions
- **🔍 Debug Hybrid Search** - Debug search functions

---

## 🔧 Troubleshooting nhanh

### ❌ VSCode không nhận .venv
```bash
# Giải pháp:
1. Ctrl+Shift+P → "Python: Select Interpreter"
2. Chọn .venv\Scripts\python.exe
3. Reload window: Ctrl+Shift+P → "Developer: Reload Window"
```

### ❌ Import error khi debug
```bash
# Kiểm tra packages:
pip list | findstr rank_bm25
pip list | findstr faiss

# Cài đặt thiếu:
pip install rank_bm25 FlagEmbedding
```

### ❌ Terminal không activate .venv
```bash
# Activate thủ công:
.\.venv\Scripts\Activate.ps1

# Hoặc cấu hình VSCode:
# File → Preferences → Settings → python.terminal.activateEnvironment: true
```

---

## 🐛 Debug Workflow

### 1. Debug build_index_for_kb()
```python
# Đặt breakpoint tại dòng 420
def build_index_for_kb(kb: str):
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    docs = load_docs_for_kb(kb)  # <- Breakpoint ở đây
    
# Debug console commands:
len(docs)           # Số documents
docs[0]['path']     # Path của document đầu tiên
len(docs[0]['text']) # Độ dài text
```

### 2. Debug hybrid_search()
```python
# Đặt breakpoint tại dòng 480
def hybrid_search(query, index, bm25, chunks, emb_model, ...):
    t0 = time.perf_counter()
    # ... breakpoint ở đây
    
# Debug console:
query               # Câu hỏi gốc
len(chunks)         # Số chunks
index.ntotal        # Số vectors trong FAISS
bm25 is not None    # BM25 có available không
```

### 3. Debug API endpoint /ask
```python
# Đặt breakpoint tại dòng 858
@app.post("/ask")
def api_ask(req: AskReq):
    debug_session_id = rag_debugger.start_session()  # <- Breakpoint
    
# Debug console:
req.question        # Câu hỏi
req.kb             # Knowledge base
req.use_hybrid     # Có dùng hybrid search không
```

---

## 📊 Monitoring và Logging

### Xem logs real-time
```python
# Trong debug console:
from rag_logger import rag_logger

# Enable debug logging:
rag_logger.config.log_level = 'DEBUG'
rag_logger.config.step_debugging = True

# Xem metrics:
rag_logger.metrics
```

### Performance tracking
```python
# Trong debug console:
from model_performance_tracker import model_tracker

# Xem performance của models:
model_tracker.get_model_performance("model_id")
```

---

## 🎮 Interactive Debug Commands

### Trong debug_hybrid_search.py:
```bash
debug> env                    # Kiểm tra environment
debug> models                 # Test model loading  
debug> index                  # Test index loading
debug> query học phần không đạt    # Process query
debug> search học phần không đạt   # Hybrid search
debug> rerank học phần không đạt   # Test reranking
debug> multihop học phần không đạt có thể học lại không  # Multi-hop
debug> quit                   # Thoát
```

---

## 🔍 Useful Debug Console Commands

### Kiểm tra môi trường:
```python
import sys
print(sys.executable)  # Python path
print(sys.path)        # Python paths

# Kiểm tra imports:
import faiss, sentence_transformers, rank_bm25
print("All imports OK")
```

### Kiểm tra models:
```python
from index_and_run import load_emb, load_llm
emb_model = load_emb()
print(f"Embedding model: {type(emb_model)}")

# Test encoding:
embeddings = emb_model.encode(["test"])
print(f"Embedding shape: {embeddings.shape}")
```

### Kiểm tra index:
```python
from index_and_run import load_index
index, chunks, bm25 = load_index("default")
print(f"FAISS vectors: {index.ntotal}")
print(f"Chunks: {len(chunks)}")
print(f"BM25 available: {bm25 is not None}")
```

---

## 📝 Keyboard Shortcuts hữu ích

- **F5** - Start debugging
- **F9** - Toggle breakpoint
- **F10** - Step over
- **F11** - Step into
- **Shift+F11** - Step out
- **Ctrl+Shift+F5** - Restart debugging
- **Ctrl+Shift+P** - Command palette
- **Ctrl+`** - Toggle terminal
- **Ctrl+Shift+`** - New terminal

---

## 🎉 Hoàn thành setup!

Sau khi hoàn thành các bước trên, bạn sẽ có:

✅ VSCode đã cấu hình đúng với .venv  
✅ Tất cả packages đã được cài đặt  
✅ Debug configurations sẵn sàng  
✅ Interactive debug tools  
✅ Logging và monitoring system  

**Bước tiếp theo**: Chạy `python debug_hybrid_search.py` để test toàn bộ system!
