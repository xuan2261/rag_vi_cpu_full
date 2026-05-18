# LangChain Integration Guide

Huong dan tich hop HVHQ RAG voi LangChain ecosystem.

---

## Cai Dat

### Optional Dependency

LangChain la optional - adapter hoat dong ca khi khong cai LangChain.

```bash
# Full LangChain support
pip install langchain langchain-core

# Kiem tra tinh kha dung
from adapters import is_langchain_available
print(is_langchain_available())  # True/False
```

---

## Quick Start

### 1. Basic Retrieval (Khong can LangChain)

```python
from adapters import get_retriever

# Factory tu dong chon retriever phu hop
retriever = get_retriever(kb_name="default", top_k=5)
docs = retriever.retrieve("Dieu 15 Luat Hai quan quy dinh gi?")

for doc in docs:
    print(f"Source: {doc.metadata['source']}")
    print(f"Score: {doc.metadata['score']:.3f}")
    print(f"Content: {doc.page_content[:200]}...")
```

### 2. LangChain Retriever

```python
from adapters import HVHQRetriever

# LangChain-compatible retriever
retriever = HVHQRetriever(
    kb_name="default",
    top_k=5,
    use_rerank=True,
    hybrid_alpha=0.75
)

# LangChain ≥0.2 API (invoke/ainvoke thay thế get_relevant_documents đã deprecated)
docs = retriever.invoke("Quy dinh nghi phep nam?")
# hoac async
docs = await retriever.ainvoke("Quy dinh nghi phep nam?")
```

> Tested against `langchain-core ≥0.2.x`. `get_relevant_documents()` / `aget_relevant_documents()` vẫn hoạt động nhưng deprecated từ LangChain 0.2.

### 3. Voi LangChain Chains

```python
from adapters import HVHQRetriever
from langchain.chains import RetrievalQA
from langchain_community.llms import LlamaCpp

# Setup LLM
llm = LlamaCpp(model_path="models/llm/qwen.gguf")

# Tao chain
chain = RetrievalQA.from_chain_type(
    llm=llm,
    retriever=HVHQRetriever(kb_name="default"),
    return_source_documents=True
)

# Query
result = chain.invoke({"query": "Dieu 15 la gi?"})
print(result["result"])
```

---

## API Reference

### get_retriever()

Factory function tra ve retriever phu hop.

```python
def get_retriever(
    kb_name: str = "default",
    top_k: int = 5,
    use_rerank: bool = True,
    hybrid_alpha: float = 0.75,
    prefer_langchain: bool = True
) -> Union[HVHQRetriever, HVHQRetrieverSimple]
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `kb_name` | str | "default" | Knowledge base name |
| `top_k` | int | 5 | So ket qua tra ve |
| `use_rerank` | bool | True | Su dung reranking |
| `hybrid_alpha` | float | 0.75 | Can bang semantic (1.0) va keyword (0.0) |
| `prefer_langchain` | bool | True | Uu tien LangChain retriever neu co |

### HVHQRetriever

LangChain BaseRetriever implementation.

```python
class HVHQRetriever(BaseRetriever):
    kb_name: str = "default"
    top_k: int = 5  # 1-50
    use_rerank: bool = True
    hybrid_alpha: float = 0.75  # 0.0-1.0
```

**Methods:**
- `invoke(query)` / `ainvoke(query)` - LangChain ≥0.2 API (khuyến nghị)
- `get_relevant_documents(query)` / `aget_relevant_documents(query)` - deprecated từ LangChain 0.2, vẫn hoạt động

**Returns:** `List[langchain_core.documents.Document]`

### HVHQRetrieverSimple

Fallback khi khong co LangChain.

```python
class HVHQRetrieverSimple:
    def retrieve(self, query: str) -> List[HVHQDocument]
```

### HVHQDocument

Document representation cho non-LangChain usage.

```python
@dataclass
class HVHQDocument:
    page_content: str
    metadata: Dict[str, Any]  # source, score, article
```

---

## Security

### kb_name Validation

Adapter validate kb_name de ngan path traversal attacks.

```python
# Valid
retriever = get_retriever(kb_name="legal_docs")
retriever = get_retriever(kb_name="kb-2024")
retriever = get_retriever(kb_name="test_kb_01")

# Invalid - raises ValueError
retriever = get_retriever(kb_name="../etc/passwd")  # path traversal
retriever = get_retriever(kb_name="kb/../../")      # slashes
retriever = get_retriever(kb_name="")               # empty
```

**Allowed characters:** `a-z`, `A-Z`, `0-9`, `_`, `-`

---

## Use Cases

### External System Integration

```python
class LegalBot:
    def __init__(self, kb_name: str = "default"):
        self.retriever = get_retriever(
            kb_name=kb_name,
            top_k=5,
            use_rerank=True
        )

    def get_context(self, question: str) -> str:
        docs = self.retriever.retrieve(question)
        if not docs:
            return "Khong tim thay thong tin."

        parts = []
        for i, doc in enumerate(docs, 1):
            source = doc.metadata.get("source", "unknown")
            parts.append(f"[{i}] ({source})\n{doc.page_content}")
        return "\n\n".join(parts)
```

### Graceful Degradation

```python
from adapters import get_retriever, is_langchain_available

if is_langchain_available():
    # Full LangChain features
    retriever = get_retriever(prefer_langchain=True)
else:
    # Fallback mode
    retriever = get_retriever(prefer_langchain=False)

# Same interface
docs = retriever.retrieve("query")
```

---

## Related Files

- `adapters/langchain_adapter.py` - Implementation (~360 LOC)
- `adapters/__init__.py` - Package exports
- `examples/langchain_integration.py` - Usage examples

> **Apr 2026 retrieval changes:** very-low-confidence guard và tighter scope filtering đã được thêm vào pipeline. Query ngoài phạm vi KB có thể trả về danh sách rỗng thay vì passage yếu — đây là hành vi đúng, không phải lỗi adapter.

## Related Docs

- [MODULES.md](./MODULES.md) - Module documentation
- [system-architecture.md](./system-architecture.md) - System architecture
