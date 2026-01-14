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

from typing import List, Optional, Dict, Any, Union
from dataclasses import dataclass
import asyncio
import logging
import re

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

# Valid kb_name pattern (alphanumeric, underscore, hyphen only)
KB_NAME_PATTERN = re.compile(r'^[a-zA-Z0-9_-]+$')


def _validate_kb_name(kb_name: str) -> str:
    """
    Validate knowledge base name to prevent path traversal attacks.

    Args:
        kb_name: Knowledge base name to validate

    Returns:
        Validated kb_name

    Raises:
        ValueError: If kb_name contains invalid characters
    """
    if not kb_name:
        raise ValueError("kb_name cannot be empty")

    if not KB_NAME_PATTERN.match(kb_name):
        raise ValueError(
            f"Invalid kb_name '{kb_name}'. Only alphanumeric, underscore, and hyphen allowed."
        )

    # Block path traversal patterns
    if ".." in kb_name or "/" in kb_name or "\\" in kb_name:
        raise ValueError(f"Invalid kb_name '{kb_name}'. Path traversal not allowed.")

    return kb_name


def _perform_search(
    state: Any,
    query: str,
    kb_name: str,
    top_k: int,
    use_rerank: bool
) -> List[Dict[str, Any]]:
    """
    Common search logic for both retrievers (DRY).

    Args:
        state: AppState instance
        query: Search query
        kb_name: Knowledge base name
        top_k: Number of results
        use_rerank: Whether to use reranking

    Returns:
        List of result dictionaries
    """
    # Validate kb_name
    kb_name = _validate_kb_name(kb_name)

    # Get index components
    index, chunks, bm25 = state.get_index(kb_name)
    emb_model = state.get_emb()

    # Perform hybrid search
    fetch_k = top_k * 2 if use_rerank else top_k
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
    if use_rerank and results:
        results = state.rerank_passages(
            query,
            results,
            top_k=top_k
        )
    else:
        results = results[:top_k]

    # Log empty results
    if not results:
        logger.warning(f"No results found for query: {query[:50]}... in kb: {kb_name}")

    return results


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
            # Validate kb_name before initialization
            _validate_kb_name(kb_name)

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
                results = _perform_search(
                    self._app_state,
                    query,
                    self.kb_name,
                    self.top_k,
                    self.use_rerank
                )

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
            """Async version - runs sync search in thread pool."""
            return await asyncio.to_thread(
                self._get_relevant_documents,
                query,
                run_manager=run_manager
            )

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
        use_rerank: bool = True,
        hybrid_alpha: float = 0.75
    ):
        # Validate kb_name
        _validate_kb_name(kb_name)

        self.kb_name = kb_name
        self.top_k = top_k
        self.use_rerank = use_rerank
        self.hybrid_alpha = hybrid_alpha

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
            results = _perform_search(
                self._app_state,
                query,
                self.kb_name,
                self.top_k,
                self.use_rerank
            )

            # Convert to HVHQDocument
            documents = [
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

            logger.debug(f"Retrieved {len(documents)} documents for query: {query[:50]}...")
            return documents

        except Exception as e:
            logger.error(f"Error in simple retriever: {e}")
            return []


def get_retriever(
    kb_name: str = "default",
    top_k: int = 5,
    use_rerank: bool = True,
    hybrid_alpha: float = 0.75,
    prefer_langchain: bool = True
) -> Union[HVHQRetriever, HVHQRetrieverSimple]:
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
        use_rerank=use_rerank,
        hybrid_alpha=hybrid_alpha
    )


def is_langchain_available() -> bool:
    """Check if LangChain is available."""
    return LANGCHAIN_AVAILABLE
