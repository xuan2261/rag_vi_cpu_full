"""
Core package for RAG Vietnamese System - Học viện Hải quân Việt Nam.

Import directly from sub-modules instead of this package:
    from core.config_values import get_config, RAGConfig
    from core.rag_context import get_rag_context, RAGContext
    from core.text_processing import normalize_text
    from core.search import hybrid_search
"""

# Only re-export the most essential symbols
from .config_values import RAGConfig, get_config
from .rag_context import RAGContext, get_rag_context, init_rag_context

__all__ = [
    "RAGConfig",
    "get_config",
    "RAGContext",
    "get_rag_context",
    "init_rag_context",
]

__version__ = "1.0.0"
__author__ = "Học viện Hải quân"
