"""
RAG Context - Dependency Injection Container for RAG System.

This module provides a central container for all dependencies used
throughout the RAG system, eliminating global state and enabling
better testability and modularity.
"""

import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .config_values import RAGConfig, get_config


class RAGContext:
    """
    Central dependency injection container for RAG system.

    This class holds all shared state and dependencies:
    - Model loaders and caches
    - Loggers and debuggers
    - Configuration values
    - KB Manager and App Config

    Usage:
        ctx = RAGContext.get_instance()
        llm = ctx.get_llm()
        emb = ctx.get_emb()
    """

    _instance: Optional["RAGContext"] = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        # Configuration
        self._config: Optional[RAGConfig] = None

        # Model caches
        self._llm_cache: Any = None
        self._emb_cache: Any = None
        self._reranker_cache: Any = None
        self._index_cache: Dict[str, Any] = {}
        self._cache_lock = threading.Lock()

        # Current model paths
        self._current_llm_path: str = ""
        self._current_emb_path: str = ""

        # Managers
        self._kb_manager: Any = None
        self._app_config: Any = None

        # Loggers
        self._rag_logger: Any = None
        self._rag_debugger: Any = None
        self._model_tracker: Any = None

        # Function references (for dependency injection)
        self._llm_loader: Optional[Callable] = None
        self._emb_loader: Optional[Callable] = None
        self._index_loader: Optional[Callable] = None
        self._reranker_loader: Optional[Callable] = None

        # Search functions
        self._hybrid_search: Optional[Callable] = None
        self._rerank_passages: Optional[Callable] = None
        self._multi_hop_context: Optional[Callable] = None
        self._try_canonical_answer: Optional[Callable] = None
        self._format_context: Optional[Callable] = None
        self._reorder_context: Optional[Callable] = None
        self._filter_context_by_query_intent: Optional[Callable] = None

        # Text processing functions
        self._normalize_text: Optional[Callable] = None
        self._clean_response_text: Optional[Callable] = None
        self._nice_title: Optional[Callable] = None
        self._tokenize_vi: Optional[Callable] = None
        self._expand_query: Optional[Callable] = None
        self._detect_role_from_query: Optional[Callable] = None

    @classmethod
    def get_instance(cls) -> "RAGContext":
        """Get singleton instance"""
        if cls._instance is None:
            cls._instance = RAGContext()
        return cls._instance

    @classmethod
    def reset_instance(cls):
        """Reset singleton instance (for testing)"""
        cls._instance = None

    # ==================== Configuration ====================

    @property
    def config(self) -> RAGConfig:
        """Get configuration"""
        if self._config is None:
            self._config = get_config()
        return self._config

    def set_config(self, config: RAGConfig):
        """Set configuration"""
        self._config = config

    # ==================== Managers ====================

    @property
    def kb_manager(self):
        return self._kb_manager

    def set_kb_manager(self, manager):
        self._kb_manager = manager

    @property
    def app_config(self):
        return self._app_config

    def set_app_config(self, config):
        self._app_config = config

    # ==================== Loggers ====================

    @property
    def logger(self):
        return self._rag_logger

    def set_logger(self, logger):
        self._rag_logger = logger

    @property
    def debugger(self):
        return self._rag_debugger

    def set_debugger(self, debugger):
        self._rag_debugger = debugger

    @property
    def model_tracker(self):
        return self._model_tracker

    def set_model_tracker(self, tracker):
        self._model_tracker = tracker

    # ==================== Model Paths ====================

    @property
    def current_llm_path(self) -> str:
        return self._current_llm_path or self.config.GGUF_PATH

    def set_current_llm_path(self, path: str):
        self._current_llm_path = path

    @property
    def current_emb_path(self) -> str:
        return self._current_emb_path or self.config.EMB_MODEL_NAME

    def set_current_emb_path(self, path: str):
        self._current_emb_path = path

    # ==================== Model Loaders ====================

    def set_llm_loader(self, loader: Callable):
        self._llm_loader = loader

    def set_emb_loader(self, loader: Callable):
        self._emb_loader = loader

    def set_index_loader(self, loader: Callable):
        self._index_loader = loader

    def set_reranker_loader(self, loader: Callable):
        self._reranker_loader = loader

    def get_llm(self, model_path: Optional[str] = None):
        """Get LLM model (cached)"""
        if self._llm_loader:
            return self._llm_loader(model_path)
        raise RuntimeError("LLM loader not configured")

    def get_emb(self, model_path: Optional[str] = None):
        """Get embedding model (cached)"""
        if self._emb_loader:
            return self._emb_loader(model_path)
        raise RuntimeError("Embedding loader not configured")

    def get_index(self, kb: str):
        """Get index for knowledge base (cached)"""
        if self._index_loader:
            return self._index_loader(kb)
        raise RuntimeError("Index loader not configured")

    def get_reranker(self):
        """Get reranker model (cached)"""
        if self._reranker_loader:
            return self._reranker_loader()
        return None

    # ==================== Search Functions ====================

    def set_hybrid_search(self, fn: Callable):
        self._hybrid_search = fn

    @property
    def hybrid_search(self):
        return self._hybrid_search

    def set_rerank_passages(self, fn: Callable):
        self._rerank_passages = fn

    @property
    def rerank_passages(self):
        return self._rerank_passages

    def set_multi_hop_context(self, fn: Callable):
        self._multi_hop_context = fn

    @property
    def multi_hop_context(self):
        return self._multi_hop_context

    def set_try_canonical_answer(self, fn: Callable):
        self._try_canonical_answer = fn

    @property
    def try_canonical_answer(self):
        return self._try_canonical_answer

    def set_format_context(self, fn: Callable):
        self._format_context = fn

    @property
    def format_context(self):
        return self._format_context

    def set_reorder_context(self, fn: Callable):
        self._reorder_context = fn

    @property
    def reorder_context(self):
        return self._reorder_context

    def set_filter_context_by_query_intent(self, fn: Callable):
        self._filter_context_by_query_intent = fn

    @property
    def filter_context_by_query_intent(self):
        return self._filter_context_by_query_intent

    # ==================== Text Processing ====================

    def set_normalize_text(self, fn: Callable):
        self._normalize_text = fn

    @property
    def normalize_text(self):
        return self._normalize_text

    def set_clean_response_text(self, fn: Callable):
        self._clean_response_text = fn

    @property
    def clean_response_text(self):
        return self._clean_response_text

    def set_nice_title(self, fn: Callable):
        self._nice_title = fn

    @property
    def nice_title(self):
        return self._nice_title

    def set_tokenize_vi(self, fn: Callable):
        self._tokenize_vi = fn

    @property
    def tokenize_vi(self):
        return self._tokenize_vi

    def set_expand_query(self, fn: Callable):
        self._expand_query = fn

    @property
    def expand_query(self):
        return self._expand_query

    def set_detect_role_from_query(self, fn: Callable):
        self._detect_role_from_query = fn

    @property
    def detect_role_from_query(self):
        return self._detect_role_from_query

    # ==================== Cache Management ====================

    def clear_llm_cache(self):
        """Clear LLM cache"""
        with self._cache_lock:
            if self._llm_cache is not None:
                del self._llm_cache
                self._llm_cache = None

    def clear_emb_cache(self):
        """Clear embedding cache"""
        with self._cache_lock:
            if self._emb_cache is not None:
                del self._emb_cache
                self._emb_cache = None

    def clear_index_cache(self, kb: Optional[str] = None):
        """Clear index cache for specific KB or all"""
        with self._cache_lock:
            if kb is None:
                self._index_cache.clear()
            elif kb in self._index_cache:
                del self._index_cache[kb]

    def clear_all_caches(self):
        """Clear all model caches"""
        self.clear_llm_cache()
        self.clear_emb_cache()
        self.clear_index_cache()


def get_rag_context() -> RAGContext:
    """Get singleton RAGContext instance"""
    return RAGContext.get_instance()


def init_rag_context(
    config: Optional[RAGConfig] = None,
    kb_manager=None,
    app_config=None,
    rag_logger=None,
    rag_debugger=None,
    model_tracker=None,
    current_llm_path: Optional[str] = None,
    current_emb_path: Optional[str] = None,
    llm_loader: Optional[Callable] = None,
    emb_loader: Optional[Callable] = None,
    index_loader: Optional[Callable] = None,
    reranker_loader: Optional[Callable] = None,
    hybrid_search: Optional[Callable] = None,
    rerank_passages: Optional[Callable] = None,
    multi_hop_context: Optional[Callable] = None,
    try_canonical_answer: Optional[Callable] = None,
    format_context: Optional[Callable] = None,
    reorder_context: Optional[Callable] = None,
    filter_context_by_query_intent: Optional[Callable] = None,
    normalize_text: Optional[Callable] = None,
    clean_response_text: Optional[Callable] = None,
    nice_title: Optional[Callable] = None,
    tokenize_vi: Optional[Callable] = None,
    expand_query: Optional[Callable] = None,
    detect_role_from_query: Optional[Callable] = None,
) -> RAGContext:
    """
    Initialize RAGContext with all dependencies.
    Call once during application startup.
    """
    ctx = get_rag_context()

    if config:
        ctx.set_config(config)
    if kb_manager:
        ctx.set_kb_manager(kb_manager)
    if app_config:
        ctx.set_app_config(app_config)
    if rag_logger:
        ctx.set_logger(rag_logger)
    if rag_debugger:
        ctx.set_debugger(rag_debugger)
    if model_tracker:
        ctx.set_model_tracker(model_tracker)
    if current_llm_path:
        ctx.set_current_llm_path(current_llm_path)
    if current_emb_path:
        ctx.set_current_emb_path(current_emb_path)
    if llm_loader:
        ctx.set_llm_loader(llm_loader)
    if emb_loader:
        ctx.set_emb_loader(emb_loader)
    if index_loader:
        ctx.set_index_loader(index_loader)
    if reranker_loader:
        ctx.set_reranker_loader(reranker_loader)
    if hybrid_search:
        ctx.set_hybrid_search(hybrid_search)
    if rerank_passages:
        ctx.set_rerank_passages(rerank_passages)
    if multi_hop_context:
        ctx.set_multi_hop_context(multi_hop_context)
    if try_canonical_answer:
        ctx.set_try_canonical_answer(try_canonical_answer)
    if format_context:
        ctx.set_format_context(format_context)
    if reorder_context:
        ctx.set_reorder_context(reorder_context)
    if filter_context_by_query_intent:
        ctx.set_filter_context_by_query_intent(filter_context_by_query_intent)
    if normalize_text:
        ctx.set_normalize_text(normalize_text)
    if clean_response_text:
        ctx.set_clean_response_text(clean_response_text)
    if nice_title:
        ctx.set_nice_title(nice_title)
    if tokenize_vi:
        ctx.set_tokenize_vi(tokenize_vi)
    if expand_query:
        ctx.set_expand_query(expand_query)
    if detect_role_from_query:
        ctx.set_detect_role_from_query(detect_role_from_query)

    return ctx
