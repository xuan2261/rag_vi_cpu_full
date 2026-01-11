# 📋 TODO: Các Đề Xuất Cải Thiện Chưa Triển Khai

> **Dự án**: RAG Vietnamese CPU  
> **Ngày tạo**: 19/12/2025  
> **Nguồn**: Phân tích từ file `Đọc và phân tích codebase RAG tiếng Việt.md`

---

## 📊 Tổng Quan Tiến Độ

| Danh mục | Đã triển khai | Chưa triển khai |
|----------|---------------|-----------------|
| HIGH PRIORITY | 3/4 | 1/4 |
| MEDIUM PRIORITY | 2/4 | 2/4 |
| LOW PRIORITY | 1/4 | 3/4 |
| **Tổng** | **6/12** | **6/12** |

---

## ✅ Đã Triển Khai (Không cần làm)

- [x] **Hybrid Search (FAISS + BM25)** - `index_and_run.py`
- [x] **Reranker Integration (BGE-v2-m3)** - `index_and_run.py`
- [x] **REST API (FastAPI)** - `index_and_run.py`
- [x] **Advanced Logging** - `rag_logger.py`
- [x] **KB Manager** - `kb_manager.py`
- [x] **Debug System** - `rag_debugger.py`

---

## 🔴 HIGH PRIORITY - Chưa Triển Khai

### 1. Response Streaming
**Vấn đề**: User phải đợi lâu mới thấy câu trả lời đầy đủ.

**Giải pháp**: Stream response từng token.

**Code mẫu** - `streaming_handler.py`:
```python
from langchain.callbacks.base import BaseCallbackHandler
from queue import Queue

class StreamingCallbackHandler(BaseCallbackHandler):
    """Callback handler for streaming responses."""
    
    def __init__(self, queue: Queue):
        self.queue = queue
        self.streaming_active = False
    
    def on_llm_start(self, *args, **kwargs):
        """Called when LLM starts."""
        self.streaming_active = True
    
    def on_llm_new_token(self, token: str, **kwargs):
        """Called when new token is generated."""
        if self.streaming_active:
            self.queue.put(token)
    
    def on_llm_end(self, *args, **kwargs):
        """Called when LLM ends."""
        self.streaming_active = False
        self.queue.put(None)  # Signal end
```

**Tích hợp vào FastAPI**:
```python
from fastapi.responses import StreamingResponse
from queue import Queue
from threading import Thread

@app.post("/ask/stream")
async def ask_stream(req: AskReq):
    """Stream response endpoint."""
    queue = Queue()
    
    def generate():
        # Start LLM generation in background
        # ... existing code với callback
        pass
    
    thread = Thread(target=generate)
    thread.start()
    
    async def event_generator():
        while True:
            token = queue.get()
            if token is None:
                break
            yield f"data: {token}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )
```

**Độ khó**: ⭐⭐⭐ (Medium)  
**Ước tính thời gian**: 4-6 giờ

---

## 🟡 MEDIUM PRIORITY - Chưa Triển Khai

### 2. Conversation Memory
**Vấn đề**: Hệ thống không nhớ context của cuộc hội thoại trước.

**Giải pháp**: Thêm conversation memory.

**Code mẫu** - `conversation_memory.py`:
```python
from typing import List, Dict
from langchain.memory import ConversationBufferMemory
from langchain.schema import HumanMessage, AIMessage

class ConversationManager:
    """Manage conversation history and context."""
    
    def __init__(self, max_turns: int = 5):
        self.max_turns = max_turns
        self.conversations = {}  # session_id -> memory
    
    def get_memory(self, session_id: str = "default"):
        """Get or create memory for session."""
        if session_id not in self.conversations:
            self.conversations[session_id] = ConversationBufferMemory(
                memory_key="chat_history",
                return_messages=True,
                output_key="result"
            )
        return self.conversations[session_id]
    
    def add_exchange(self, session_id: str, question: str, answer: str):
        """Add Q&A exchange to memory."""
        memory = self.get_memory(session_id)
        memory.chat_memory.add_user_message(question)
        memory.chat_memory.add_ai_message(answer)
        
        # Trim if too long
        messages = memory.chat_memory.messages
        if len(messages) > self.max_turns * 2:
            memory.chat_memory.messages = messages[-(self.max_turns * 2):]
    
    def get_context(self, session_id: str) -> str:
        """Get conversation context as string."""
        memory = self.get_memory(session_id)
        messages = memory.chat_memory.messages
        
        if not messages:
            return ""
        
        context = "Lịch sử hội thoại:\n"
        for msg in messages:
            if isinstance(msg, HumanMessage):
                context += f"Người dùng: {msg.content}\n"
            elif isinstance(msg, AIMessage):
                context += f"AI: {msg.content}\n"
        
        return context
    
    def clear_session(self, session_id: str):
        """Clear conversation for session."""
        if session_id in self.conversations:
            del self.conversations[session_id]
```

**Tích hợp vào prompt**:
```python
template = """Sử dụng các thông tin sau đây và lịch sử hội thoại để trả lời câu hỏi.

{chat_history}

Ngữ cảnh từ tài liệu: {context}

Câu hỏi hiện tại: {question}

Trả lời chi tiết:"""
```

**Độ khó**: ⭐⭐⭐ (Medium)  
**Ước tính thời gian**: 3-4 giờ

---

### 3. Document Deduplication
**Vấn đề**: Có thể có chunks trùng lặp làm tăng chi phí lưu trữ và giảm chất lượng.

**Giải pháp**: Loại bỏ duplicate chunks khi ingest.

**Code mẫu** - `deduplication.py`:
```python
import hashlib
from typing import List, Set, Tuple
from langchain.schema import Document

class DocumentDeduplicator:
    """Remove duplicate documents and chunks."""
    
    def __init__(self, similarity_threshold: float = 0.95):
        self.similarity_threshold = similarity_threshold
    
    def get_content_hash(self, content: str) -> str:
        """Generate hash for content."""
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def deduplicate_exact(self, documents: List[Document]) -> Tuple[List[Document], int]:
        """
        Remove exact duplicates based on content hash.
        
        Returns:
            Tuple of (unique_documents, num_duplicates_removed)
        """
        unique_docs = []
        seen_hashes = set()
        duplicates = 0
        
        for doc in documents:
            content_hash = self.get_content_hash(doc.page_content)
            
            if content_hash not in seen_hashes:
                seen_hashes.add(content_hash)
                doc.metadata['content_hash'] = content_hash
                unique_docs.append(doc)
            else:
                duplicates += 1
        
        return unique_docs, duplicates
    
    def deduplicate_fuzzy(self, documents: List[Document]) -> Tuple[List[Document], int]:
        """
        Remove near-duplicates using MinHash LSH.
        Requires: pip install datasketch
        """
        try:
            from datasketch import MinHash, MinHashLSH
        except ImportError:
            print("Warning: datasketch not installed. Falling back to exact deduplication.")
            return self.deduplicate_exact(documents)
        
        lsh = MinHashLSH(threshold=self.similarity_threshold, num_perm=128)
        unique_docs = []
        duplicates = 0
        
        for idx, doc in enumerate(documents):
            m = MinHash(num_perm=128)
            for word in doc.page_content.split():
                m.update(word.encode('utf-8'))
            
            result = lsh.query(m)
            
            if not result:
                lsh.insert(f"doc_{idx}", m)
                unique_docs.append(doc)
            else:
                duplicates += 1
        
        return unique_docs, duplicates

# Helper function
def deduplicate_documents(documents: List[Document], method: str = 'exact') -> List[Document]:
    """Deduplicate documents."""
    deduplicator = DocumentDeduplicator()
    
    if method == 'exact':
        unique_docs, num_dups = deduplicator.deduplicate_exact(documents)
    else:
        unique_docs, num_dups = deduplicator.deduplicate_fuzzy(documents)
    
    print(f"Removed {num_dups} duplicate documents")
    return unique_docs
```

**Độ khó**: ⭐⭐ (Easy-Medium)  
**Ước tính thời gian**: 2-3 giờ

---

## 🟢 LOW PRIORITY - Chưa Triển Khai

### 4. Advanced Analytics Dashboard
**Vấn đề**: Thiếu dashboard phân tích sử dụng hệ thống.

**Giải pháp**: Tạo analytics dashboard với biểu đồ.

**Code mẫu** - Sử dụng Plotly trong Streamlit hoặc tích hợp vào HTML:

```python
import plotly.express as px
import pandas as pd
from pathlib import Path
import json

# Load query history
HISTORY_FILE = Path("query_history.json")

def load_history():
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

# Tạo biểu đồ
history = load_history()
df = pd.DataFrame(history)
df['timestamp'] = pd.to_datetime(df['timestamp'])
df['date'] = df['timestamp'].dt.date

# Queries theo ngày
queries_by_date = df.groupby('date').size().reset_index(name='count')
fig = px.line(queries_by_date, x='date', y='count', title='Số lượng truy vấn theo ngày')

# Response time distribution
fig_response = px.histogram(df, x='response_time', nbins=20, title='Phân bổ thời gian xử lý')
```

**Độ khó**: ⭐⭐⭐ (Medium)  
**Ước tính thời gian**: 4-6 giờ

---

### 5. Batch Processing với Progress Tracking
**Vấn đề**: Ingest nhiều tài liệu không có progress tracking tốt.

**Giải pháp**: Thêm batch processor với tqdm.

**Code mẫu** - `batch_processor.py`:
```python
from typing import List, Callable, Any
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed

class BatchProcessor:
    """Process items in batches with progress tracking."""
    
    def __init__(self, batch_size: int = 32, num_workers: int = 1):
        self.batch_size = batch_size
        self.num_workers = num_workers
    
    def process_sequential(
        self,
        items: List[Any],
        process_fn: Callable,
        desc: str = "Processing"
    ) -> List[Any]:
        """Process items sequentially with progress bar."""
        results = []
        
        for item in tqdm(items, desc=desc):
            try:
                result = process_fn(item)
                results.append(result)
            except Exception as e:
                print(f"Error processing item: {e}")
                continue
        
        return results
    
    def process_batched(
        self,
        items: List[Any],
        process_fn: Callable,
        desc: str = "Processing"
    ) -> List[Any]:
        """Process items in batches."""
        results = []
        total_batches = (len(items) + self.batch_size - 1) // self.batch_size
        
        for i in tqdm(range(0, len(items), self.batch_size), 
                     total=total_batches, desc=desc):
            batch = items[i:i + self.batch_size]
            try:
                batch_results = process_fn(batch)
                results.extend(batch_results)
            except Exception as e:
                print(f"Error processing batch: {e}")
                continue
        
        return results
```

**Độ khó**: ⭐⭐ (Easy)  
**Ước tính thời gian**: 2-3 giờ

---

### 6. Enhanced Document Metadata
**Vấn đề**: Metadata hiện tại rất cơ bản.

**Giải pháp**: Thêm metadata phong phú hơn khi ingest.

**Code mẫu**:
```python
from datetime import datetime
import hashlib
from pathlib import Path
from typing import List
from langchain.schema import Document

def enhance_document_metadata(documents: List[Document], data_dir: str) -> List[Document]:
    """Add enhanced metadata to documents."""
    
    for doc in documents:
        source_path = Path(doc.metadata.get('source', ''))
        
        # Basic info
        doc.metadata['filename'] = source_path.name
        doc.metadata['file_type'] = source_path.suffix
        doc.metadata['file_size'] = source_path.stat().st_size if source_path.exists() else 0
        
        # Timestamps
        doc.metadata['ingested_at'] = datetime.now().isoformat()
        if source_path.exists():
            doc.metadata['file_modified_at'] = datetime.fromtimestamp(
                source_path.stat().st_mtime
            ).isoformat()
        
        # Content hash for deduplication
        content_hash = hashlib.md5(doc.page_content.encode()).hexdigest()
        doc.metadata['content_hash'] = content_hash
        
        # Relative path
        try:
            doc.metadata['relative_path'] = str(source_path.relative_to(data_dir))
        except ValueError:
            doc.metadata['relative_path'] = str(source_path)
        
        # Content stats
        doc.metadata['char_count'] = len(doc.page_content)
        doc.metadata['word_count'] = len(doc.page_content.split())
    
    return documents
```

**Độ khó**: ⭐ (Easy)  
**Ước tính thời gian**: 1-2 giờ

---

## 📅 Lộ Trình Đề Xuất

### Tuần 1: High Priority
| Ngày | Task | Thời gian |
|------|------|-----------|
| Ngày 1-2 | Response Streaming | 4-6 giờ |

### Tuần 2: Medium Priority  
| Ngày | Task | Thời gian |
|------|------|-----------|
| Ngày 1-2 | Conversation Memory | 3-4 giờ |
| Ngày 3 | Document Deduplication | 2-3 giờ |

### Tuần 3: Low Priority
| Ngày | Task | Thời gian |
|------|------|-----------|
| Ngày 1-2 | Analytics Dashboard | 4-6 giờ |
| Ngày 3 | Batch Processing | 2-3 giờ |
| Ngày 4 | Enhanced Metadata | 1-2 giờ |

---

## 📦 Dependencies Cần Thêm

```bash
# Cho Streaming (nếu dùng SSE)
pip install sse-starlette

# Cho Deduplication (nếu dùng fuzzy matching)
pip install datasketch

# Cho Analytics Dashboard
pip install plotly

# Cho Progress Tracking
pip install tqdm
```

---

## 🎯 Ưu Tiên Triển Khai

1. **⭐⭐⭐ Response Streaming** - Cải thiện UX đáng kể
2. **⭐⭐⭐ Conversation Memory** - Tăng chất lượng hội thoại
3. **⭐⭐ Document Deduplication** - Giảm lãng phí lưu trữ
4. **⭐⭐ Analytics Dashboard** - Theo dõi sử dụng
5. **⭐ Enhanced Metadata** - Dễ triển khai
6. **⭐ Batch Processing** - Nice to have

---

*Tài liệu này được tạo dựa trên phân tích file `Đọc và phân tích codebase RAG tiếng Việt.md`*
