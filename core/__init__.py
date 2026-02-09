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
- constants.py: Constants and patterns
- detection.py: Role/rank detection functions
- search.py: Search and retrieval utilities
"""

# Text processing
# Chunking
from .chunking import (
    legal_chunk,
    legal_chunk_article_based,
    section_aware_chunks,
    simple_chunk,
)

# Config utilities (migrated from core.config to core.config_helpers)
from .config_helpers import (
    load_text_file,
    safe_bool as safe_bool_from_env,
    safe_float as safe_float_from_env,
    safe_int as safe_int_from_env,
    safe_str as safe_str_from_env,
)

# Constants
from .constants import (
    EXACT_ROLE_RANK_PATTERNS,
    INTENT_KWS,
    NEONODES,
    RE_ANNEX,
    RE_ARTICLE,
    RE_SECTION,
    ROLE_HINTS,
    ROLE_KEYWORDS,
    TERM_NORMALIZATION,
)

# Context processing
from .context import (
    filter_context_by_query_intent,
    format_context_for_llm,
    reorder_context_by_relevance,
    validate_citations_against_query,
)

# Detection
from .detection import (
    detect_intents,
    detect_role_from_chunk,
    detect_role_rank_from_chunk,
    guess_role_from_text,
    normalize_legal_terms,
)
from .health import (
    HealthChecker,
    PrometheusMetrics,
    get_metrics,
    get_system_info,
    track_request_time,
)

# KB utilities
from .kb_utils import (
    calculate_chunk_statistics,
    calculate_quality_metrics,
    update_kb_metadata_enhanced,
)

# Model loader utilities
from .model_loader import (
    ModelCache,
    calculate_model_size,
    get_model_cache,
    get_model_quantization,
    normalize_embedding_model_path,
)

# QA utilities
from .qa import try_canonical_answer

# Query processing
from .query import (
    EDU_EXPANSIONS,
    ROLE_EXPANSIONS,
    decompose_query,
    detect_rank_from_query,
    detect_role_from_query,
    expand_query,
    extract_query_keywords,
    is_role_specific_query,
)

# API responses and health
from .responses import (
    APIError,
    APIResponse,
    ErrorCode,
    PaginatedResponse,
    PaginationMeta,
    error_response,
    internal_error,
    not_found_error,
    paginate,
    service_unavailable,
    success_response,
    validation_error,
)

# Search utilities
from .search import (
    apply_role_rank_boost,
    calculate_hybrid_score,
    format_context,
    multi_hop_context,
    reorder_context,
)
from .search import (
    format_context_with_token_limit as search_format_context_with_token_limit,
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
    # Constants
    "RE_ARTICLE",
    "RE_ANNEX",
    "RE_SECTION",
    "ROLE_HINTS",
    "ROLE_KEYWORDS",
    "NEONODES",
    "INTENT_KWS",
    "TERM_NORMALIZATION",
    "EXACT_ROLE_RANK_PATTERNS",
    # Detection
    "guess_role_from_text",
    "detect_role_from_chunk",
    "detect_intents",
    "detect_role_rank_from_chunk",
    "normalize_legal_terms",
    # Search
    "format_context",
    "reorder_context",
    "calculate_hybrid_score",
    "apply_role_rank_boost",
    "multi_hop_context",
    # Model loader
    "ModelCache",
    "get_model_cache",
    "normalize_embedding_model_path",
    "calculate_model_size",
    "get_model_quantization",
    # KB utilities
    "calculate_quality_metrics",
    "calculate_chunk_statistics",
    "update_kb_metadata_enhanced",
    # RAG Context
    "RAGContext",
    "get_rag_context",
    "init_rag_context",
    # Config
    "RAGConfig",
    "get_config",
    # API responses
    "APIError",
    "APIResponse",
    "ErrorCode",
    "PaginatedResponse",
    "PaginationMeta",
    "error_response",
    "success_response",
    "paginate",
    "validation_error",
    "not_found_error",
    "internal_error",
    "service_unavailable",
    # Health and metrics
    "HealthChecker",
    "PrometheusMetrics",
    "get_metrics",
    "get_system_info",
    "track_request_time",
]

# RAG Context (dependency injection)
# Config values
from .config_values import RAGConfig, get_config
from .rag_context import RAGContext, get_rag_context, init_rag_context

__version__ = "1.0.0"
__author__ = "Học viện Hải quân"
