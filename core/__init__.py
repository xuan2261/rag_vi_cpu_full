"""
=============================================================================
                    CORE PACKAGE - RAG Vietnamese System
                    Học viện Hải quân Việt Nam
=============================================================================

Core modules for the RAG system. These modules contain reusable functions
that can be imported and used throughout the application.

Structure:
- text_processing.py: Text normalization, cleaning, tokenization
- chunking.py: Document chunking strategies
- query.py: Query expansion and role detection
- context.py: Context filtering and validation
"""

# Text processing
# Chunking
from .chunking import (
    legal_chunk,
    legal_chunk_article_based,
    section_aware_chunks,
    simple_chunk,
)

# Context processing
from .context import (
    filter_context_by_query_intent,
    format_context_for_llm,
    reorder_context_by_relevance,
    validate_citations_against_query,
)

# Query processing
from .query import (
    EDU_EXPANSIONS,
    ROLE_EXPANSIONS,
    detect_rank_from_query,
    detect_role_from_query,
    expand_query,
    extract_query_keywords,
    is_role_specific_query,
)
from .text_processing import (
    clean_response_text,
    estimate_tokens,
    format_context_with_token_limit,
    nice_title,
    normalize_text,
    tokenize_vi,
)

__all__ = [
    # Text processing
    "normalize_text",
    "tokenize_vi",
    "clean_response_text",
    "estimate_tokens",
    "format_context_with_token_limit",
    "nice_title",
    # Chunking
    "section_aware_chunks",
    "legal_chunk_article_based",
    "legal_chunk",
    "simple_chunk",
    # Query
    "detect_role_from_query",
    "detect_rank_from_query",
    "expand_query",
    "extract_query_keywords",
    "is_role_specific_query",
    "EDU_EXPANSIONS",
    "ROLE_EXPANSIONS",
    # Context
    "filter_context_by_query_intent",
    "validate_citations_against_query",
    "reorder_context_by_relevance",
    "format_context_for_llm",
]

__version__ = "1.0.0"
__author__ = "Học viện Hải quân"
