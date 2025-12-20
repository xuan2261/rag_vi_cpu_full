"""
=============================================================================
                    TEXT PROCESSING UTILITIES
                    HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================

Text processing utilities for Vietnamese language: normalization, tokenization,
query expansion, and role detection.
"""

import re
from functools import lru_cache
from typing import List, Optional

# Import từ legal_utils
from .legal_utils import INTENT_KWS, ROLE_KEYWORDS, detect_intents

# =============================================================================
#                    QUERY EXPANSION DICTIONARIES
# =============================================================================

# Education-specific expansions
EDU_EXPANSIONS = [
    (
        "không đạt",
        "học lại thi lại cải thiện điểm đăng ký học lại điểm F điểm D đánh giá lại phúc khảo",
    ),
    ("học phần", "môn học mô-đun tín chỉ chương trình đào tạo"),
    ("điểm", "điểm chữ điểm số thang điểm quy định đánh giá kết quả"),
]

# Role-specific expansion terms - MUST MATCH ROLE METADATA
ROLE_EXPANSIONS = {
    "giang_vien": [
        "giảng viên",
        "giảng dạy",
        "ngạch giảng viên",
        "giảng viên chính",
        "giảng viên cao cấp",
        "ngạch chính",
        "Phụ lục III",
        "giảng dạy đại học",
        "giáo viên",
        "thầy cô",
        "nhà giáo",
        "học hàm",
        "giáo sư",
        "phó giáo sư",
    ],
    "nghien_cuu": [
        "nghiên cứu viên",
        "nghiên cứu viên chính",
        "nghiên cứu viên cao cấp",
        "NCV",
        "NCV chính",
        "NCV cao cấp",
        "nghiên cứu khoa học",
        "hoạt động nghiên cứu",
        "nhiệm vụ khoa học",
        "đề tài nghiên cứu",
        "bài báo khoa học",
    ],
    "ky_su": [
        "kỹ sư",
        "ngành kỹ thuật",
        "quản lý kỹ thuật",
        "chuyên môn kỹ thuật",
        "kỹ thuật viên",
        "chuyên gia kỹ thuật",
        "công nghệ",
        "kỹ năng kỹ thuật",
    ],
}

# =============================================================================
#                    TEXT NORMALIZATION
# =============================================================================


def normalize_text(t: str) -> str:
    """Chuẩn hóa văn bản: loại bỏ khoảng trắng thừa, ký tự đặc biệt"""
    t = t.replace("\u00a0", " ").strip()
    t = re.sub(r"\s+", " ", t)
    return t


def tokenize_vi(s: str) -> List[str]:
    """Tokenize văn bản tiếng Việt thành các từ"""
    return re.findall(r"\w+", (s or "").lower(), flags=re.UNICODE)


# =============================================================================
#                    ROLE DETECTION
# =============================================================================


def detect_role_from_query(q: str) -> Optional[str]:
    """Phát hiện role/chức danh từ câu hỏi"""
    q_lower = q.lower()
    for role, keywords in ROLE_KEYWORDS.items():
        for keyword in keywords:
            if keyword in q_lower:
                return role
    return None


# =============================================================================
#                    QUERY EXPANSION
# =============================================================================


def expand_query(q: str) -> str:
    """Enhanced query expansion với intent detection và legal-aware expansion"""
    q_norm = normalize_text(q)
    q2 = q_norm
    low = q_norm.lower()

    # STEP 1: Intent-based expansion
    intents = detect_intents(q_norm)
    for intent in intents:
        if intent in INTENT_KWS:
            intent_terms = " ".join(INTENT_KWS[intent][:3])
            q2 += " " + intent_terms

    # STEP 2: Education-specific expansion
    for key, extra in EDU_EXPANSIONS:
        if key in low:
            q2 += " " + extra

    # STEP 3: Role-specific expansion (CAREFUL with ranks)
    detected_role = detect_role_from_query(q_norm)
    if detected_role and detected_role in ROLE_EXPANSIONS:
        role_terms_to_add = []
        base_terms = ROLE_EXPANSIONS[detected_role]

        # Add general terms (NOT containing "chính" or "cao cấp")
        for term in base_terms:
            if "chính" not in term and "cao cấp" not in term:
                role_terms_to_add.append(term)

        # If query has "chính" or "cao cấp", add those variants
        if "chính" in low:
            role_terms_to_add.extend([t for t in base_terms if "chính" in t])
        if "cao cấp" in low:
            role_terms_to_add.extend([t for t in base_terms if "cao cấp" in t])

        # Deduplicate and join
        final_role_terms = " ".join(
            sorted(set(role_terms_to_add), key=role_terms_to_add.index)
        )
        q2 += " " + final_role_terms

    return q2


def expand_query_with_logging(q: str, logger=None) -> str:
    """Query expansion with logging support"""
    q_norm = normalize_text(q)
    q_expanded = expand_query(q)
    if logger:
        logger.step_debugging(f"Query expansion: '{q_norm}' → '{q_expanded}'")
    return q_expanded


# =============================================================================
#                    QUERY DECOMPOSITION
# =============================================================================


def decompose_query_simple(q: str) -> List[str]:
    """Simple query decomposition without LLM (fallback)"""
    separators = [" và ", " hoặc ", "; ", ", "]
    sub_queries = [q]
    for sep in separators:
        new_queries = []
        for sq in sub_queries:
            new_queries.extend(sq.split(sep))
        sub_queries = new_queries
    result = [normalize_text(sq) for sq in sub_queries if sq.strip()]
    return result[:3]


# =============================================================================
#                    UTILITY FUNCTIONS
# =============================================================================


def nice_title(path: str) -> str:
    """Extract nice title from file path (remove extension)"""
    from pathlib import Path

    name = Path(path).name
    return re.sub(r"\.[A-Za-z0-9]+$", "", name)


def extract_keywords(text: str, top_n: int = 10) -> List[str]:
    """Extract top keywords from text (simple frequency-based)"""
    tokens = tokenize_vi(text)
    freq = {}
    for token in tokens:
        if len(token) > 2:
            freq[token] = freq.get(token, 0) + 1
    sorted_keywords = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    return [kw for kw, count in sorted_keywords[:top_n]]


# =============================================================================
#                    CACHING FOR PERFORMANCE
# =============================================================================


@lru_cache(maxsize=1000)
def cached_expand_query(q: str) -> str:
    """Cached version of expand_query for frequently asked questions"""
    return expand_query(q)


@lru_cache(maxsize=500)
def cached_tokenize(text: str) -> tuple:
    """Cached tokenization (returns tuple for hashability)"""
    return tuple(tokenize_vi(text))
