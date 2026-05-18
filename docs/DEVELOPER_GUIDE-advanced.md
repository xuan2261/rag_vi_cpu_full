# Hướng Dẫn Phát Triển - Nâng Cao

Phần nâng cao của hướng dẫn phát triển, bao gồm Debug, Best Practices và Troubleshooting.

---

## Mục Lục

1. [Debug và Logging](#1-debug-và-logging)
2. [Best Practices](#2-best-practices)
3. [Troubleshooting](#3-troubleshooting)
4. [Advanced Patterns](#4-advanced-patterns)

---

## 1. Debug và Logging

### 1.1 Sử Dụng RAG Logger

```python
from core import get_rag_context

ctx = get_rag_context()
logger = ctx.rag_logger

# Các levels
logger.debug("Chi tiết debug")
logger.info("Thông tin chung")
logger.warning("Cảnh báo")
logger.error("Lỗi")
```

### 1.2 Sử Dụng RAG Debugger

```python
ctx = get_rag_context()
debugger = ctx.rag_debugger

# Log từng step của RAG pipeline
debugger.log_step("search", {
    "query": query,
    "results_count": len(results),
    "top_score": results[0]["score"] if results else 0
})

debugger.log_step("rerank", {
    "input_count": len(results),
    "output_count": len(reranked)
})

debugger.log_step("generate", {
    "context_tokens": token_count,
    "response_tokens": response_tokens
})
```

### 1.3 Debug Session Files

Sessions được lưu trong `debug/sessions/`:

```json
{
  "session_id": "abc123",
  "timestamp": "2024-01-15T10:30:00",
  "steps": [
    {
      "name": "search",
      "data": { "query": "...", "results_count": 10 },
      "duration_ms": 150
    },
    {
      "name": "rerank",
      "data": { "input_count": 10, "output_count": 5 },
      "duration_ms": 200
    }
  ]
}
```

### 1.4 Performance Profiling

```python
import time
from contextlib import contextmanager

@contextmanager
def timer(name: str, logger=None):
    start = time.perf_counter()
    yield
    elapsed = time.perf_counter() - start
    msg = f"{name}: {elapsed:.3f}s"
    if logger:
        logger.info(msg)
    else:
        print(msg)

# Sử dụng
with timer("hybrid_search", logger):
    results = hybrid_search(query, kb)
```

---

## 2. Best Practices

### 2.1 Code Style

```python
# Đúng: Type hints đầy đủ
def process_query(
    query: str,
    top_k: int = 5,
    logger: Optional[logging.Logger] = None,
) -> List[Dict[str, Any]]:
    pass

# Sai: Thiếu type hints
def process_query(query, top_k=5, logger=None):
    pass
```

### 2.2 Dependency Injection

```python
# Đúng: Inject dependencies
def search(
    query: str,
    search_fn: Callable,  # Injected
    rerank_fn: Callable,  # Injected
):
    results = search_fn(query)
    return rerank_fn(results)

# Sai: Hard-coded dependencies
def search(query: str):
    from some_module import search_impl, rerank_impl
    results = search_impl(query)
    return rerank_impl(results)
```

### 2.3 Error Handling

```python
# Đúng: Specific exceptions với context
def load_index(kb_name: str):
    index_path = INDEX_DIR / kb_name / "faiss.index"
    if not index_path.exists():
        raise FileNotFoundError(
            f"Index not found for KB '{kb_name}': {index_path}"
        )
    return faiss.read_index(str(index_path))

# Sai: Generic exceptions
def load_index(kb_name: str):
    try:
        return faiss.read_index(str(INDEX_DIR / kb_name / "faiss.index"))
    except:
        raise Exception("Failed to load index")
```

### 2.4 Configuration

```python
# Đúng: Sử dụng RAGConfig trực tiếp
from core.config_values import RAGConfig

config = RAGConfig()
chunk_size = config.CHUNK_SIZE

# Sai: Hard-coded values
chunk_size = 512
```

### 2.5 Singleton Reset trong Tests

```python
def setup_method(self):
    from core.config_values import RAGConfig
    from core.rag_context import RAGContext

    RAGConfig.reset()
    RAGContext.reset()
```

### 2.6 Frontend XSS Protection

```javascript
// Đúng: Sử dụng DOMPurify cho user content
function displayContent(userContent) {
  const sanitized = DOMPurify.sanitize(userContent, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "li"],
    ALLOWED_ATTR: ["class"],
  });
  element.innerHTML = sanitized;
}

// Sai: innerHTML trực tiếp với user content
function displayContent(userContent) {
  element.innerHTML = userContent; // XSS vulnerability!
}
```

### 2.7 Debouncing User Input

```javascript
// Đúng: Debounce search input
const debouncedSearch = debounce((query) => {
  performSearch(query);
}, 300);

searchInput.addEventListener("input", (e) => {
  debouncedSearch(e.target.value);
});

// Sai: Search on every keystroke
searchInput.addEventListener("input", (e) => {
  performSearch(e.target.value); // Too many requests!
});
```

### 2.8 LocalStorage Caching

```javascript
// Sử dụng CacheManager cho API responses
const data = await CacheManager.fetch("/api/data", {}, 5 * 60 * 1000);

// Sử dụng SettingsManager cho user preferences
SettingsManager.set("theme", "dark");
const theme = SettingsManager.get("theme");
```

---

## 3. Troubleshooting

### 3.1 Common Issues

#### Import Errors

```python
# Lỗi: ModuleNotFoundError: No module named 'core'

# Giải pháp: Thêm project root vào PYTHONPATH
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
```

#### Singleton State Issues

```python
# Lỗi: Config values không đúng sau khi thay đổi .env

# Giải pháp: Reset singleton
from core.config_values import RAGConfig
RAGConfig.reset()
config = RAGConfig()  # Reload từ env
```

#### Memory Issues

```python
# Lỗi: Out of memory khi load models

# Giải pháp 1: Giảm context length
CTX_LEN=8192  # Thay vì 16384

# Giải pháp 2: Sử dụng model nhỏ hơn
# Giải pháp 3: Clear cache sau khi dùng
ctx.clear_all_caches()
```

#### LangChain Adapter Graceful Degradation

```python
# Nếu LangChain không được cài, adapter tự động fallback sang HVHQRetrieverSimple.
# Kiểm tra:
from adapters import is_langchain_available
print(is_langchain_available())  # False → dùng HVHQRetrieverSimple

# Interface giống nhau dù dùng retriever nào:
retriever = get_retriever(prefer_langchain=False)
docs = retriever.retrieve("query")  # HVHQDocument list
```

> Lưu ý (Apr 2026): retrieval có thêm very-low-confidence guard và scope filtering. Query ngoài KB có thể trả về danh sách rỗng thay vì passage yếu.

### 3.2 Debug Checklist

1. **Check logs:** `debug/sessions/` và console output
2. **Verify config:** Print `get_config().__dict__`
3. **Check dependencies:** `ctx = get_rag_context(); print(ctx.hybrid_search)`
4. **Test isolation:** Reset singletons trước test
5. **Memory:** Monitor với `psutil` hoặc task manager

### 3.3 Getting Help

- Xem logs: `tail -f debug/sessions/*.json`
- Check API docs: `http://localhost:8686/docs`
- Run tests: `pytest -v --tb=long`

---

## 4. Advanced Patterns

### 4.1 Multi-hop Reasoning

```python
# Sử dụng multi-hop context cho câu hỏi phức tạp
from core.search import multi_hop_context

results = multi_hop_context(
    q="So sánh quy định A và B",
    kb="legal_docs",
    emb_model=emb,
    llm=llm,
    load_index_fn=load_index,
    decompose_query_fn=decompose_query,
    hybrid_search_fn=hybrid_search,
    rerank_passages_fn=rerank_passages,
    top_k=5
)
```

### 4.2 Hybrid Search với Custom Alpha

```python
# Điều chỉnh trọng số semantic vs keyword
results = hybrid_search(
    query="quy định nghỉ phép",
    kb_name="noi_quy",
    emb_model=emb,
    index=faiss_index,
    bm25=bm25_index,
    metadata=doc_metadata,
    top_k=10,
    alpha=0.7  # 0.7 = 70% semantic, 30% keyword
)
```

### 4.3 Streaming Responses

```python
# Xử lý SSE streaming
async def stream_response(query: str):
    from routes.ask_streaming_handler import create_streaming_response_generator

    generator = create_streaming_response_generator(
        question=query,
        kb="default",
        llm=llm,
        search_fn=hybrid_search,
        rerank_fn=rerank_passages,
        format_context_fn=format_context
    )

    async for chunk in generator:
        yield chunk
```

### 4.4 Hot-reload Configuration

```python
# Hot-reload prompts without restart
from core.prompt_manager import get_prompt_manager

manager = get_prompt_manager()
manager.reload()  # Reload templates from disk

# Hot-reload intents
from core.intent_classifier import get_intent_classifier
classifier = get_intent_classifier()
classifier.reload()
```

### 4.5 V2.5 Components

Các singleton mới trong v2.5 — dùng pattern tương tự `RAGConfig`/`RAGContext`:

```python
# Prompt Manager
from core.prompt_manager import get_prompt_manager
manager = get_prompt_manager()
manager.reload()  # hot-reload templates

# Conversation Manager
from core.conversation_memory import get_conversation_manager
conv_mgr = get_conversation_manager()
conv_mgr.reset()  # dùng trong tests

# Semantic Router / Intent Classifier
from core.intent_classifier import get_intent_classifier
classifier = get_intent_classifier()
classifier.reload()

# Response Validator
from core.response_validator import get_response_validator
validator = get_response_validator()
```

**Pattern reset trong tests:**
```python
def setup_method(self):
    from core.config_values import RAGConfig
    from core.rag_context import RAGContext
    from core.conversation_memory import get_conversation_manager

    RAGConfig.reset()
    RAGContext.reset()
    get_conversation_manager().reset()
```

---

## Tài Liệu Liên Quan

- [DEVELOPER_GUIDE.md](./DEVELOPER_GUIDE.md) - Cài đặt cơ bản
- [API_REFERENCE.md](./API_REFERENCE.md) - Core endpoints (canonical)
- [API_DOCS.md](./API_DOCS.md) - API overview
- [API_REFERENCE-extended.md](./API_REFERENCE-extended.md) - Prompts, Analytics, API v1