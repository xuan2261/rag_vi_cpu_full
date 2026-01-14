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
