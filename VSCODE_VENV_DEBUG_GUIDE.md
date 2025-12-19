# Hướng dẫn VSCode Virtual Environment và Debug cho RAG System

## 📋 Mục lục
1. [Quản lý Virtual Environment trong VSCode](#1-quản-lý-virtual-environment-trong-vscode)
2. [Debug Python Code với Virtual Environment](#2-debug-python-code-với-virtual-environment)
3. [Terminal và Package Management](#3-terminal-và-package-management)
4. [Troubleshooting Common Issues](#4-troubleshooting-common-issues)
5. [Advanced Debug Techniques](#5-advanced-debug-techniques)

---

## 1. Quản lý Virtual Environment trong VSCode

### 1.1 Chọn Python Interpreter từ .venv

#### Cách 1: Command Palette (Khuyến nghị)
```
1. Mở VSCode trong thư mục project
2. Nhấn Ctrl+Shift+P (Windows) hoặc Cmd+Shift+P (Mac)
3. Gõ "Python: Select Interpreter"
4. Chọn interpreter từ .venv:
   - Windows: .venv\Scripts\python.exe
   - Linux/Mac: .venv/bin/python
```

#### Cách 2: Status Bar
```
1. Nhìn xuống status bar (thanh dưới cùng VSCode)
2. Click vào phần hiển thị Python version
3. Chọn interpreter từ .venv
```

#### Cách 3: Settings.json
```json
{
    "python.defaultInterpreterPath": "./.venv/Scripts/python.exe",
    "python.terminal.activateEnvironment": true
}
```

### 1.2 Verify môi trường đang sử dụng

#### Kiểm tra trong Python Terminal:
```python
import sys
print(sys.executable)
# Kết quả mong đợi: E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\.venv\Scripts\python.exe

import site
print(site.getsitepackages())
# Kết quả mong đợi: paths chứa .venv
```

#### Kiểm tra packages đã cài:
```bash
pip list
# Hoặc
python -m pip list
```

### 1.3 Switch giữa các môi trường khác nhau

#### Tạo workspace settings cho project:
```json
// .vscode/settings.json
{
    "python.defaultInterpreterPath": "./.venv/Scripts/python.exe",
    "python.terminal.activateEnvironment": true,
    "python.linting.enabled": true,
    "python.linting.pylintEnabled": false,
    "python.linting.flake8Enabled": true,
    "python.formatting.provider": "black"
}
```

---

## 2. Debug Python Code với Virtual Environment

### 2.1 Cấu hình launch.json cho RAG System

Tạo file `.vscode/launch.json`:

```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "RAG Server Debug",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/index_and_run.py",
            "args": ["--host", "127.0.0.1", "--port", "8008"],
            "console": "integratedTerminal",
            "cwd": "${workspaceFolder}",
            "env": {
                "PYTHONPATH": "${workspaceFolder}",
                "RAG_LOG_LEVEL": "DEBUG"
            },
            "python": "${workspaceFolder}/.venv/Scripts/python.exe",
            "justMyCode": false
        },
        {
            "name": "Build Index Debug",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/index_and_run.py",
            "args": ["--build-index", "--kb", "default"],
            "console": "integratedTerminal",
            "cwd": "${workspaceFolder}",
            "python": "${workspaceFolder}/.venv/Scripts/python.exe"
        },
        {
            "name": "Test RAG Functions",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/comprehensive_rag_test.py",
            "console": "integratedTerminal",
            "cwd": "${workspaceFolder}",
            "python": "${workspaceFolder}/.venv/Scripts/python.exe"
        },
        {
            "name": "Debug Current File",
            "type": "python",
            "request": "launch",
            "program": "${file}",
            "console": "integratedTerminal",
            "cwd": "${workspaceFolder}",
            "python": "${workspaceFolder}/.venv/Scripts/python.exe"
        }
    ]
}
```

### 2.2 Debug các functions chính của RAG

#### Debug build_index_for_kb():
```python
# Đặt breakpoint tại dòng 420 trong index_and_run.py
def build_index_for_kb(kb: str):
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    docs = load_docs_for_kb(kb)  # <- Breakpoint ở đây
    chunks = []
    # ... rest of function
```

#### Debug hybrid_search():
```python
# Đặt breakpoint tại dòng 480
@rag_debugger.trace_function()
def hybrid_search(query, index, bm25, chunks, emb_model, top_k=5, pool=None, alpha=None, bm25_boost=None):
    t0 = time.perf_counter()
    # ... breakpoint ở đây để xem query processing
```

#### Debug load_index():
```python
# Đặt breakpoint tại dòng 334
def load_index(kb: str):
    global _index_cache
    if kb in _index_cache:  # <- Breakpoint để kiểm tra cache
        return _index_cache[kb]
```

### 2.3 Debug FastAPI Endpoints

#### Debug /ask endpoint:
```python
# Đặt breakpoint tại dòng 858
@app.post("/ask")
def api_ask(req: AskReq):
    debug_session_id = rag_debugger.start_session()  # <- Breakpoint
    # ... debug request processing
```

#### Sử dụng Debug Console:
```python
# Trong debug console, bạn có thể:
req.question  # Xem câu hỏi
req.kb        # Xem knowledge base
len(chunks)   # Số lượng chunks
ctx_items     # Context items được retrieve
```

---

## 3. Terminal và Package Management

### 3.1 Đảm bảo Terminal sử dụng đúng .venv

#### Kiểm tra terminal activation:
```bash
# Terminal sẽ hiển thị (.venv) ở đầu dòng
(.venv) PS E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full>

# Nếu không có (.venv), activate thủ công:
.\.venv\Scripts\Activate.ps1
```

#### Cấu hình VSCode tự động activate:
```json
// settings.json
{
    "python.terminal.activateEnvironment": true,
    "terminal.integrated.defaultProfile.windows": "PowerShell"
}
```

### 3.2 Cài đặt packages vào đúng môi trường

#### Cài đặt rank_bm25 (thiếu trong requirements.txt):
```bash
# Đảm bảo đang trong .venv
pip install rank_bm25

# Hoặc cài tất cả dependencies:
pip install -r requirements.txt
pip install rank_bm25 FlagEmbedding llama-cpp-python
```

#### Kiểm tra packages đã cài:
```bash
pip list | findstr -i "rank_bm25"
pip list | findstr -i "faiss"
pip list | findstr -i "sentence"
```

#### Update requirements.txt:
```bash
pip freeze > requirements_full.txt
```

### 3.3 Kiểm tra PATH và PYTHONPATH

#### Trong Python console:
```python
import sys
print("Python executable:", sys.executable)
print("Python path:", sys.path)

# Kiểm tra có thể import các modules:
try:
    from rank_bm25 import BM25Okapi
    print("✓ rank_bm25 imported successfully")
except ImportError as e:
    print("✗ rank_bm25 import failed:", e)

try:
    import faiss
    print("✓ faiss imported successfully")
except ImportError as e:
    print("✗ faiss import failed:", e)
```

---

## 4. Troubleshooting Common Issues

### 4.1 VSCode không nhận diện .venv

#### Giải pháp 1: Reload Window
```
Ctrl+Shift+P → "Developer: Reload Window"
```

#### Giải pháp 2: Xóa cache VSCode
```bash
# Đóng VSCode, xóa thư mục:
rm -rf .vscode/settings.json
# Mở lại VSCode và chọn interpreter
```

#### Giải pháp 3: Recreate .venv
```bash
# Backup requirements
pip freeze > requirements_backup.txt

# Remove old venv
Remove-Item -Recurse -Force .venv

# Create new venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements_backup.txt
```

### 4.2 Fix lỗi import modules từ .venv

#### Lỗi: ModuleNotFoundError
```python
# Kiểm tra trong debug console:
import sys
sys.path.insert(0, '.')  # Add current directory
sys.path.insert(0, '.venv/Lib/site-packages')
```

#### Cấu hình PYTHONPATH trong launch.json:
```json
{
    "env": {
        "PYTHONPATH": "${workspaceFolder}:${workspaceFolder}/.venv/Lib/site-packages"
    }
}
```

### 4.3 Lỗi packages không tìm thấy

#### Kiểm tra virtual environment:
```bash
# Trong terminal VSCode:
where python
# Kết quả mong đợi: .venv\Scripts\python.exe

pip show rank_bm25
pip show faiss-cpu
```

#### Reinstall packages:
```bash
pip uninstall rank_bm25 -y
pip install rank_bm25

pip uninstall faiss-cpu -y  
pip install faiss-cpu
```

---

## 5. Advanced Debug Techniques

### 5.1 Debug với Logging System

#### Enable debug logging:
```python
# Trong debug console hoặc code:
import os
os.environ['RAG_LOG_LEVEL'] = 'DEBUG'
os.environ['RAG_LOG_STEP_DEBUG'] = '1'

# Reload logging config:
from rag_logger import rag_logger
rag_logger.config.log_level = 'DEBUG'
rag_logger._setup_loggers()
```

#### Xem debug logs:
```python
# Trong debug session:
rag_logger.step_debugging("Custom debug message")
rag_logger.retrieval_performance("Performance info")
```

### 5.2 Debug Performance Issues

#### Monitor memory usage:
```python
import psutil
import os

def debug_memory():
    process = psutil.Process(os.getpid())
    memory_info = process.memory_info()
    print(f"RSS: {memory_info.rss / 1024 / 1024:.1f} MB")
    print(f"VMS: {memory_info.vms / 1024 / 1024:.1f} MB")

# Gọi trong debug console
debug_memory()
```

#### Profile function execution:
```python
import time
import functools

def debug_timer(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        end = time.perf_counter()
        print(f"{func.__name__} took {end - start:.3f}s")
        return result
    return wrapper

# Sử dụng decorator trong debug
@debug_timer
def hybrid_search(...):
    # function code
```

### 5.3 Interactive Debug với RAG Components

#### Debug embedding model:
```python
# Trong debug console:
emb_model = load_emb()
test_query = "học phần không đạt"
embeddings = emb_model.encode([test_query])
print(f"Embedding shape: {embeddings.shape}")
```

#### Debug FAISS search:
```python
# Load index và test search:
index, chunks, bm25 = load_index("default")
print(f"Index size: {index.ntotal}")
print(f"Chunks count: {len(chunks)}")

# Test search:
query_emb = emb_model.encode(["học phần không đạt"])
D, I = index.search(query_emb.astype('float32'), 5)
print(f"Search results: {I[0]}")
print(f"Scores: {D[0]}")
```

#### Debug BM25:
```python
# Test BM25 search:
if bm25:
    from index_and_run import tokenize_vi
    tokens = tokenize_vi("học phần không đạt")
    scores = bm25.get_scores(tokens)
    top_indices = scores.argsort()[-5:][::-1]
    print(f"BM25 top results: {top_indices}")
    print(f"BM25 scores: {scores[top_indices]}")
```

---

## 🎯 Quick Start Checklist

- [ ] VSCode đã chọn đúng Python interpreter từ .venv
- [ ] Terminal hiển thị (.venv) prefix
- [ ] Tất cả packages trong requirements.txt đã được cài
- [ ] rank_bm25 và FlagEmbedding đã được cài thêm
- [ ] File .vscode/launch.json đã được tạo
- [ ] Test import các modules chính thành công
- [ ] Debug session có thể chạy index_and_run.py
- [ ] Breakpoints hoạt động trong các functions chính

## 🔧 Useful VSCode Extensions

- Python (Microsoft)
- Python Debugger (Microsoft) 
- Pylance (Microsoft)
- Python Docstring Generator
- autoDocstring
- Python Test Explorer

---

*Hướng dẫn này được tạo cho hệ thống RAG Tiếng Việt - Khoa Kỹ thuật Cơ sở, Học viện Hải quân*
