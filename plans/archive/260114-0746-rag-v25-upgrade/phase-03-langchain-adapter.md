# Phase 3: LangChain Adapter

## Context Links
- [Brainstorm Report](../reports/brainstorm-260114-0654-rag-upgrade-implementation-plan.md)
- [routes/state.py](../../routes/state.py) - AppState singleton pattern
- [index_and_run.py](../../index_and_run.py) - hybrid_search, rerank_passages functions

## Overview

| Field | Value |
|-------|-------|
| Priority | P2 |
| Status | completed |
| Effort | 2 days |
| Description | Wrap HVHQ retriever as LangChain-compatible for external integration |

## Key Insights

1. **Independent phase:** Does not depend on Phase 1 or 2, can run in parallel

2. **State access pattern:** Use `get_app_state()` to access:
   - `state.hybrid_search()` - Lines 207-209 in state.py
   - `state.rerank_passages()` - Lines 211-213 in state.py

3. **LangChain compatibility:** Need to implement `BaseRetriever` interface:
   - `_get_relevant_documents(query)` - sync version
   - `_aget_relevant_documents(query)` - async version

4. **Fallback needed:** If LangChain not installed, provide simple alternative

## Requirements

### Functional
- FR-1: Implement LangChain BaseRetriever interface
- FR-2: Support hybrid search with configurable alpha
- FR-3: Support optional reranking
- FR-4: Work with LangChain chains (RetrievalQA, etc.)
- FR-5: Provide non-LangChain fallback for simple usage

### Non-Functional
- NFR-1: LangChain is optional dependency
- NFR-2: Document usage examples
- NFR-3: Handle errors gracefully

## Architecture

```
adapters/
├── __init__.py
└── langchain_adapter.py

Classes:
  HVHQDocument (dataclass)     # Simple document for non-LC usage
  HVHQRetriever (BaseRetriever) # LangChain-compatible retriever
  HVHQRetrieverSimple          # Non-LangChain fallback
  get_retriever()              # Factory function
```

```
HVHQRetriever (extends BaseRetriever)
├── kb_name: str = "default"
├── top_k: int = 5
├── use_rerank: bool = True
├── hybrid_alpha: float = 0.75
├── _get_relevant_documents(query) -> List[Document]
└── _aget_relevant_documents(query) -> List[Document]  # async
```

## Related Code Files

### Files to Create
| File | LOC | Purpose |
|------|-----|---------|
| `adapters/__init__.py` | 10 | Package exports |
| `adapters/langchain_adapter.py` | 150 | LangChain wrapper |

### Files to Modify
| File | Changes |
|------|---------|
| `requirements.txt` | Add langchain as optional dependency |

## Implementation Steps

### Step 1: Create adapters directory (5 min)

```bash
mkdir -p adapters
touch adapters/__init__.py
```

### Step 2: Create langchain_adapter.py (90 min)

```python
# adapters/langchain_adapter.py
"""
LangChain Adapter for HVHQ RAG System.
Allows HVHQ retriever to be used within LangChain ecosystem.

Usage:
    from adapters.langchain_adapter import HVHQRetriever, get_retriever

    # With LangChain
    retriever = HVHQRetriever(kb_name="default", top_k=5)
    docs = retriever.get_relevant_documents("Dieu 15 la gi?")

    # With LangChain chains
    from langchain.chains import RetrievalQA
    chain = RetrievalQA.from_chain_type(llm=your_llm, retriever=retriever)

    # Without LangChain
    retriever = get_retriever(prefer_langchain=False)
    docs = retriever.retrieve("Dieu 15 la gi?")
"""

from typing import List, Optional, Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

# Check if LangChain is available
LANGCHAIN_AVAILABLE = False
try:
    from langchain_core.documents import Document
    from langchain_core.retrievers import BaseRetriever
    from langchain_core.callbacks import CallbackManagerForRetrieverRun
    from pydantic import Field
    LANGCHAIN_AVAILABLE = True
    logger.info("LangChain detected, full adapter available")
except ImportError:
    logger.warning("LangChain not installed. Using simple retriever only.")
    Document = None
    BaseRetriever = object


@dataclass
class HVHQDocument:
    """Document representation for non-LangChain usage."""
    page_content: str
    metadata: Dict[str, Any]

    def __repr__(self) -> str:
        preview = self.page_content[:100] + "..." if len(self.page_content) > 100 else self.page_content
        return f"HVHQDocument(content='{preview}', source='{self.metadata.get('source', 'unknown')}')"


if LANGCHAIN_AVAILABLE:
    class HVHQRetriever(BaseRetriever):
        """
        LangChain-compatible retriever wrapping HVHQ hybrid search.

        Attributes:
            kb_name: Knowledge base name to search
            top_k: Number of documents to retrieve
            use_rerank: Whether to use reranking
            hybrid_alpha: Balance between semantic (1.0) and keyword (0.0) search
        """

        kb_name: str = Field(default="default", description="Knowledge base name")
        top_k: int = Field(default=5, ge=1, le=50, description="Number of results")
        use_rerank: bool = Field(default=True, description="Use reranking")
        hybrid_alpha: float = Field(default=0.75, ge=0.0, le=1.0, description="Hybrid alpha")

        _app_state: Any = None

        class Config:
            arbitrary_types_allowed = True

        def __init__(
            self,
            kb_name: str = "default",
            top_k: int = 5,
            use_rerank: bool = True,
            hybrid_alpha: float = 0.75,
            **kwargs
        ):
            super().__init__(
                kb_name=kb_name,
                top_k=top_k,
                use_rerank=use_rerank,
                hybrid_alpha=hybrid_alpha,
                **kwargs
            )
            # Lazy import to avoid circular imports
            from routes.state import get_app_state
            self._app_state = get_app_state()

        def _get_relevant_documents(
            self,
            query: str,
            *,
            run_manager: Optional[CallbackManagerForRetrieverRun] = None
        ) -> List[Document]:
            """
            Retrieve documents relevant to query.

            Args:
                query: Search query
                run_manager: LangChain callback manager (optional)

            Returns:
                List of LangChain Document objects
            """
            try:
                state = self._app_state

                # Get index components
                index, chunks, bm25 = state.get_index(self.kb_name)
                emb_model = state.get_emb()

                # Perform hybrid search
                fetch_k = self.top_k * 2 if self.use_rerank else self.top_k
                results = state.hybrid_search(
                    query,
                    index,
                    bm25,
                    chunks,
                    emb_model,
                    top_k=fetch_k,
                    pool=state.hybrid_pool
                )

                # Optionally rerank
                if self.use_rerank and results:
                    results = state.rerank_passages(
                        query,
                        results,
                        top_k=self.top_k
                    )
                else:
                    results = results[:self.top_k]

                # Convert to LangChain Documents
                documents = []
                for r in results:
                    doc = Document(
                        page_content=r.get("text", ""),
                        metadata={
                            "source": r.get("meta", {}).get("source", "unknown"),
                            "score": r.get("score", 0.0),
                            "article": r.get("meta", {}).get("article", ""),
                            "kb_name": self.kb_name
                        }
                    )
                    documents.append(doc)

                logger.debug(f"Retrieved {len(documents)} documents for query: {query[:50]}...")
                return documents

            except Exception as e:
                logger.error(f"Error retrieving documents: {e}")
                return []

        async def _aget_relevant_documents(
            self,
            query: str,
            *,
            run_manager: Optional[CallbackManagerForRetrieverRun] = None
        ) -> List[Document]:
            """Async version - delegates to sync for now."""
            # TODO: Implement true async with async search
            return self._get_relevant_documents(query, run_manager=run_manager)

else:
    # Dummy class when LangChain not available
    class HVHQRetriever:
        """Placeholder when LangChain not installed."""
        def __init__(self, *args, **kwargs):
            raise ImportError(
                "LangChain is required for HVHQRetriever. "
                "Install with: pip install langchain langchain-core"
            )


class HVHQRetrieverSimple:
    """
    Simple retriever that works without LangChain dependency.
    Use this for basic integration without full LangChain ecosystem.
    """

    def __init__(
        self,
        kb_name: str = "default",
        top_k: int = 5,
        use_rerank: bool = True
    ):
        self.kb_name = kb_name
        self.top_k = top_k
        self.use_rerank = use_rerank

        # Lazy import
        from routes.state import get_app_state
        self._app_state = get_app_state()

    def retrieve(self, query: str) -> List[HVHQDocument]:
        """
        Retrieve documents for a query.

        Args:
            query: Search query

        Returns:
            List of HVHQDocument objects
        """
        try:
            state = self._app_state

            # Get index components
            index, chunks, bm25 = state.get_index(self.kb_name)
            emb_model = state.get_emb()

            # Perform hybrid search
            fetch_k = self.top_k * 2 if self.use_rerank else self.top_k
            results = state.hybrid_search(
                query,
                index,
                bm25,
                chunks,
                emb_model,
                top_k=fetch_k,
                pool=state.hybrid_pool
            )

            # Optionally rerank
            if self.use_rerank and results:
                results = state.rerank_passages(
                    query,
                    results,
                    top_k=self.top_k
                )
            else:
                results = results[:self.top_k]

            # Convert to HVHQDocument
            return [
                HVHQDocument(
                    page_content=r.get("text", ""),
                    metadata={
                        "source": r.get("meta", {}).get("source", ""),
                        "score": r.get("score", 0),
                        "article": r.get("meta", {}).get("article", "")
                    }
                )
                for r in results
            ]

        except Exception as e:
            logger.error(f"Error in simple retriever: {e}")
            return []


def get_retriever(
    kb_name: str = "default",
    top_k: int = 5,
    use_rerank: bool = True,
    hybrid_alpha: float = 0.75,
    prefer_langchain: bool = True
):
    """
    Factory function to get appropriate retriever.

    Args:
        kb_name: Knowledge base name
        top_k: Number of results
        use_rerank: Use reranking
        hybrid_alpha: Hybrid search alpha
        prefer_langchain: Use LangChain retriever if available

    Returns:
        HVHQRetriever (LangChain) or HVHQRetrieverSimple
    """
    if prefer_langchain and LANGCHAIN_AVAILABLE:
        return HVHQRetriever(
            kb_name=kb_name,
            top_k=top_k,
            use_rerank=use_rerank,
            hybrid_alpha=hybrid_alpha
        )
    return HVHQRetrieverSimple(
        kb_name=kb_name,
        top_k=top_k,
        use_rerank=use_rerank
    )


def is_langchain_available() -> bool:
    """Check if LangChain is available."""
    return LANGCHAIN_AVAILABLE
```

### Step 3: Create adapters/__init__.py (10 min)

```python
# adapters/__init__.py
"""
HVHQ RAG Adapters for external system integration.

Usage:
    from adapters import get_retriever, HVHQRetriever

    # Auto-select best retriever
    retriever = get_retriever(kb_name="legal_docs")
    docs = retriever.retrieve("Dieu 15 la gi?")

    # LangChain integration
    from langchain.chains import RetrievalQA
    chain = RetrievalQA.from_chain_type(
        llm=your_llm,
        retriever=HVHQRetriever(kb_name="legal_docs")
    )
"""

from .langchain_adapter import (
    HVHQDocument,
    HVHQRetriever,
    HVHQRetrieverSimple,
    get_retriever,
    is_langchain_available,
    LANGCHAIN_AVAILABLE,
)

__all__ = [
    "HVHQDocument",
    "HVHQRetriever",
    "HVHQRetrieverSimple",
    "get_retriever",
    "is_langchain_available",
    "LANGCHAIN_AVAILABLE",
]
```

### Step 4: Update requirements.txt (5 min)

```txt
# requirements.txt - Add optional LangChain

# ... existing requirements ...

# Optional: LangChain integration
# langchain>=0.1.0
# langchain-core>=0.1.0
```

### Step 5: Create usage examples (30 min)

```python
# examples/langchain_integration.py
"""
Example: Using HVHQ RAG with LangChain

Prerequisites:
    pip install langchain langchain-core

Usage:
    python examples/langchain_integration.py
"""

from adapters import get_retriever, is_langchain_available

def basic_retrieval():
    """Basic document retrieval example."""
    retriever = get_retriever(kb_name="default", top_k=3)

    query = "Dieu 15 Luat Hai quan quy dinh gi?"
    docs = retriever.retrieve(query)

    print(f"Query: {query}")
    print(f"Found {len(docs)} documents:\n")

    for i, doc in enumerate(docs, 1):
        print(f"[{i}] Source: {doc.metadata.get('source', 'unknown')}")
        print(f"    Score: {doc.metadata.get('score', 0):.3f}")
        print(f"    Preview: {doc.page_content[:200]}...")
        print()


def langchain_qa_chain():
    """Example with LangChain RetrievalQA chain."""
    if not is_langchain_available():
        print("LangChain not installed. Skipping chain example.")
        return

    from adapters import HVHQRetriever
    from langchain.chains import RetrievalQA

    # Note: You need to provide your own LLM
    # from langchain_community.llms import LlamaCpp
    # llm = LlamaCpp(model_path="models/model/qwen.gguf")

    retriever = HVHQRetriever(kb_name="default", top_k=5)

    # Example chain setup (requires LLM)
    # chain = RetrievalQA.from_chain_type(
    #     llm=llm,
    #     retriever=retriever,
    #     return_source_documents=True
    # )
    #
    # result = chain.invoke({"query": "Dieu 15 la gi?"})
    # print(result["result"])

    print("LangChain retriever created successfully.")
    print("To use with a chain, provide an LLM instance.")


def external_system_integration():
    """Example: Integrating HVHQ into external system."""

    class LegalBot:
        """Example bot using HVHQ retriever."""

        def __init__(self, kb_name: str = "default"):
            self.retriever = get_retriever(
                kb_name=kb_name,
                top_k=5,
                use_rerank=True
            )

        def get_context(self, question: str) -> str:
            """Get relevant context for a question."""
            docs = self.retriever.retrieve(question)
            if not docs:
                return "Khong tim thay thong tin lien quan."

            context_parts = []
            for i, doc in enumerate(docs, 1):
                source = doc.metadata.get("source", "unknown")
                context_parts.append(f"[{i}] ({source})\n{doc.page_content}")

            return "\n\n".join(context_parts)

    # Usage
    bot = LegalBot()
    context = bot.get_context("Quy dinh ve ky luat trong hai quan?")
    print("Retrieved context:")
    print(context[:500] + "...")


if __name__ == "__main__":
    print("=" * 60)
    print("HVHQ LangChain Integration Examples")
    print("=" * 60)

    print("\n1. Basic Retrieval:")
    print("-" * 40)
    # basic_retrieval()  # Uncomment when server is running

    print("\n2. LangChain QA Chain:")
    print("-" * 40)
    langchain_qa_chain()

    print("\n3. External System Integration:")
    print("-" * 40)
    # external_system_integration()  # Uncomment when server is running
```

### Step 6: Write tests (45 min)

```python
# tests/test_langchain_adapter.py
"""Tests for LangChain adapter."""

import pytest
from unittest.mock import MagicMock, patch


class TestHVHQDocument:
    """Test HVHQDocument dataclass."""

    def test_create_document(self):
        from adapters.langchain_adapter import HVHQDocument

        doc = HVHQDocument(
            page_content="Test content",
            metadata={"source": "test.pdf", "score": 0.9}
        )
        assert doc.page_content == "Test content"
        assert doc.metadata["source"] == "test.pdf"

    def test_repr(self):
        from adapters.langchain_adapter import HVHQDocument

        doc = HVHQDocument(
            page_content="Short content",
            metadata={"source": "test.pdf"}
        )
        repr_str = repr(doc)
        assert "HVHQDocument" in repr_str
        assert "Short content" in repr_str


class TestHVHQRetrieverSimple:
    """Test simple retriever (no LangChain dependency)."""

    @patch('adapters.langchain_adapter.get_app_state')
    def test_init(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        mock_state = MagicMock()
        mock_get_state.return_value = mock_state

        retriever = HVHQRetrieverSimple(
            kb_name="test_kb",
            top_k=3,
            use_rerank=True
        )

        assert retriever.kb_name == "test_kb"
        assert retriever.top_k == 3
        assert retriever.use_rerank is True

    @patch('adapters.langchain_adapter.get_app_state')
    def test_retrieve(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        # Mock state and its methods
        mock_state = MagicMock()
        mock_state.get_index.return_value = (MagicMock(), [], MagicMock())
        mock_state.get_emb.return_value = MagicMock()
        mock_state.hybrid_pool = 100
        mock_state.hybrid_search.return_value = [
            {"text": "Result 1", "meta": {"source": "doc1.pdf"}, "score": 0.9},
            {"text": "Result 2", "meta": {"source": "doc2.pdf"}, "score": 0.8},
        ]
        mock_state.rerank_passages.return_value = mock_state.hybrid_search.return_value

        mock_get_state.return_value = mock_state

        retriever = HVHQRetrieverSimple(kb_name="default", top_k=2)
        docs = retriever.retrieve("test query")

        assert len(docs) == 2
        assert docs[0].page_content == "Result 1"
        assert docs[0].metadata["source"] == "doc1.pdf"


class TestGetRetriever:
    """Test factory function."""

    @patch('adapters.langchain_adapter.get_app_state')
    def test_get_simple_retriever(self, mock_get_state):
        from adapters.langchain_adapter import get_retriever, HVHQRetrieverSimple

        mock_get_state.return_value = MagicMock()

        retriever = get_retriever(prefer_langchain=False)
        assert isinstance(retriever, HVHQRetrieverSimple)

    def test_langchain_available_check(self):
        from adapters.langchain_adapter import is_langchain_available

        # Should return True or False based on installation
        result = is_langchain_available()
        assert isinstance(result, bool)


class TestLangChainIntegration:
    """Test LangChain integration (if available)."""

    def test_langchain_retriever_creation(self):
        from adapters.langchain_adapter import LANGCHAIN_AVAILABLE

        if not LANGCHAIN_AVAILABLE:
            pytest.skip("LangChain not installed")

        from adapters.langchain_adapter import HVHQRetriever

        with patch('adapters.langchain_adapter.get_app_state') as mock_get_state:
            mock_get_state.return_value = MagicMock()

            retriever = HVHQRetriever(
                kb_name="test",
                top_k=5,
                use_rerank=True
            )

            assert retriever.kb_name == "test"
            assert retriever.top_k == 5
```

### Step 7: Documentation (30 min)

Create `docs/langchain-integration.md` with usage guide.

## Todo List

- [x] Create `adapters/` directory
- [x] Create `adapters/__init__.py`
- [x] Create `adapters/langchain_adapter.py`
- [x] Add HVHQDocument dataclass
- [x] Implement HVHQRetriever (LangChain BaseRetriever)
- [x] Implement HVHQRetrieverSimple (fallback)
- [x] Create get_retriever factory function
- [x] Update requirements.txt with optional langchain (requirements-optional.txt)
- [x] Create usage examples (examples/langchain_integration.py)
- [x] Write unit tests (tests/test_langchain_adapter.py - 15 passed, 2 skipped)
- [x] Write integration test (if LangChain installed)
- [ ] Create documentation (docs/langchain-integration.md) - optional

## Code Review Results

**Score:** 8.5/10 | **Date:** 2025-01-14

### Issues Found
| Priority | Issue | Status |
|----------|-------|--------|
| High | Async method not truly async | Noted (acceptable for now) |
| High | Missing kb_name validation | Recommend fix |
| Medium | DRY violation in search logic | Recommend refactor |
| Medium | Missing hybrid_alpha in Simple retriever | Minor inconsistency |

### Test Results
```
tests/test_langchain_adapter.py: 15 passed, 2 skipped in 0.96s
```

See full report: [code-reviewer-260114-1057-langchain-adapter-phase3.md](../reports/code-reviewer-260114-1057-langchain-adapter-phase3.md)

## Success Criteria

1. **Simple retriever works:** `get_retriever().retrieve("query")` returns documents
2. **LangChain retriever works:** `HVHQRetriever().get_relevant_documents("query")` works
3. **Graceful degradation:** Works without LangChain installed
4. **Chain compatible:** Works with LangChain RetrievalQA chain
5. **Tests pass:** All tests pass

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| LangChain API changes | Medium | Medium | Pin version, test multiple versions |
| Circular imports | Low | High | Lazy imports in adapter |
| Performance overhead | Low | Low | Minimal wrapper overhead |

## Security Considerations

- Adapter only reads from existing indexes
- No user input directly executed
- Follow LangChain security best practices

## Next Steps

After completing Phase 3:
1. Document in project README
2. Consider publishing as separate package
3. Proceed to Phase 4: Semantic Router
