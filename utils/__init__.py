"""Utils package for RAG system"""

# Error messages
from .error_messages import (
    format_file_size,
    format_kb_list,
    get_error_message,
    get_info_message,
    get_success_message,
    get_warning_message,
)

# Legal utilities
from .legal_utils import (
    EXACT_ROLE_RANK_PATTERNS,
    INTENT_KWS,
    NEONODES,
    ROLE_HINTS,
    ROLE_KEYWORDS,
    detect_intents,
    detect_role_from_chunk,
    detect_role_rank_from_chunk,
    guess_role_from_text,
    normalize_legal_terms,
)

__all__ = [
    # Error messages
    "get_error_message",
    "get_success_message",
    "get_warning_message",
    "get_info_message",
    "format_kb_list",
    "format_file_size",
    # Legal utilities
    "ROLE_KEYWORDS",
    "ROLE_HINTS",
    "EXACT_ROLE_RANK_PATTERNS",
    "INTENT_KWS",
    "NEONODES",
    "detect_role_from_chunk",
    "detect_role_rank_from_chunk",
    "detect_intents",
    "guess_role_from_text",
    "normalize_legal_terms",
]
