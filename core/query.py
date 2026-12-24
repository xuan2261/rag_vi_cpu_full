"""
=============================================================================
                    CORE QUERY PROCESSING MODULE
                    RAG Vietnamese System - Học viện Hải quân
=============================================================================

Query processing functions for expansion, role detection, and normalization.
"""

import re
from functools import lru_cache
from typing import List, Optional, Tuple

from core.prompt_safety import escape_user_query
from core.text_processing import normalize_text
from utils.legal_utils import (
    INTENT_KWS,
    ROLE_KEYWORDS,
    detect_intents,
)

# Education-related query expansions
EDU_EXPANSIONS: List[Tuple[str, str]] = [
    ("điều kiện", "yêu cầu tiêu chuẩn cần có"),
    ("yêu cầu", "điều kiện tiêu chuẩn"),
    ("tiêu chuẩn", "điều kiện yêu cầu"),
    ("ngoại ngữ", "tiếng anh bậc khung năng lực"),
    ("tin học", "công nghệ thông tin máy tính"),
    ("bằng cấp", "học vị chứng chỉ văn bằng"),
    ("thạc sĩ", "sau đại học cao học"),
    ("tiến sĩ", "nghiên cứu sinh"),
    ("kinh nghiệm", "thâm niên năm công tác"),
    ("giảng dạy", "đứng lớp giảng bài"),
    ("nghiên cứu", "khoa học công trình"),
    ("thi lại", "điểm đánh giá học phần dưới 5,0 điểm thi kết thúc học phần dưới 5,0 lần thứ hai"),
    ("trưởng khoa", "các khoa giảng viên nhiệm vụ của các khoa"),
    ("kết thúc môn", "kết thúc học phần"),
    ("vào phòng thi", "điều kiện dự thi kết thúc học phần"),
]

# Role-specific expansions
ROLE_EXPANSIONS = {
    "giang_vien": [
        "giảng viên",
        "giáo viên",
        "nhà giáo",
        "giảng dạy",
        "đứng lớp",
        "giảng viên chính",
        "giảng viên cao cấp",
    ],
    "nghien_cuu": [
        "nghiên cứu viên",
        "nghiên cứu",
        "khoa học",
        "nghiên cứu viên chính",
        "nghiên cứu viên cao cấp",
    ],
    "ky_su": [
        "kỹ sư",
        "kỹ thuật",
        "công nghệ",
        "kỹ sư chính",
        "kỹ sư cao cấp",
    ],
}


def detect_role_from_query(q: str) -> Optional[str]:
    """
    Phát hiện role/chức danh từ câu hỏi

    Args:
        q (str): Câu hỏi của người dùng

    Returns:
        str|None: Role được phát hiện hoặc None
    """
    q_lower = q.lower()

    # Kiểm tra từng role theo thứ tự ưu tiên
    for role, keywords in ROLE_KEYWORDS.items():
        for keyword in keywords:
            if keyword in q_lower:
                return role

    return None


def detect_rank_from_query(q: str) -> Optional[str]:
    """
    Phát hiện rank (cấp bậc) từ câu hỏi

    Args:
        q: Query string

    Returns:
        'cao_cap', 'chinh', or None
    """
    q_lower = q.lower()

    # Check cao_cap first (more specific)
    if "cao cấp" in q_lower or "hạng i" in q_lower:
        return "cao_cap"

    # Then check chinh
    if "chính" in q_lower or "hạng ii" in q_lower:
        return "chinh"

    return None


@lru_cache(maxsize=1000)
def expand_query(q: str, include_role_terms: bool = True) -> str:
    """
    Enhanced query expansion với intent detection và legal-aware expansion

    Args:
        q (str): Câu hỏi gốc
        include_role_terms: Whether to include role-specific terms

    Returns:
        str: Câu hỏi đã được mở rộng
    """
    q = escape_user_query(q)
    q_norm = normalize_text(q)
    q2 = q_norm
    low = q_norm.lower()

    # Intent-based expansion
    intents = detect_intents(q_norm)
    for intent in intents:
        if intent in INTENT_KWS:
            intent_terms = " ".join(INTENT_KWS[intent][:3])  # Limit to 3 terms
            q2 += " " + intent_terms

    negated_retake = "thi lại" in low and any(
        phrase in low
        for phrase in ("không phải", "không cần", "khong phai", "khong can")
    )

    # Mở rộng theo từ điển giáo dục
    edu_added = 0
    for key, extra in EDU_EXPANSIONS:
        if key == "thi lại" and negated_retake:
            continue
        if key in low:
            if edu_added < 3:
                q2 += " " + extra
                edu_added += 1

    # Mở rộng theo chức danh được phát hiện
    if include_role_terms:
        from utils.legal_utils import detect_role_and_rank_from_query
        detected_role, _ = detect_role_and_rank_from_query(q_norm)
        if detected_role and detected_role in ROLE_EXPANSIONS:
            role_terms_to_add = []
            base_terms = ROLE_EXPANSIONS[detected_role]

            # Thêm các từ khóa không chứa "chính" hoặc "cao cấp"
            for term in base_terms:
                if "chính" not in term and "cao cấp" not in term:
                    role_terms_to_add.append(term)

            # Nếu query gốc đã có "chính" hoặc "cao cấp", thêm biến thể
            if "chính" in low:
                role_terms_to_add.extend([t for t in base_terms if "chính" in t])
            if "cao cấp" in low:
                role_terms_to_add.extend([t for t in base_terms if "cao cấp" in t])

            # Loại bỏ trùng lặp và lấy top 2
            final_role_terms = " ".join(
                sorted(set(role_terms_to_add), key=role_terms_to_add.index)[:2]
            )
            if final_role_terms:
                q2 += " " + final_role_terms

    return q2


def extract_query_keywords(q: str) -> List[str]:
    """
    Extract important keywords from query for highlighting

    Args:
        q: Query string

    Returns:
        List of keywords
    """
    q_lower = q.lower()
    keywords = []

    # Role keywords
    role = detect_role_from_query(q)
    if role and role in ROLE_KEYWORDS:
        for kw in ROLE_KEYWORDS[role]:
            if kw in q_lower:
                keywords.append(kw)

    # Rank keywords
    rank = detect_rank_from_query(q)
    if rank == "cao_cap":
        keywords.append("cao cấp")
    elif rank == "chinh":
        keywords.append("chính")

    # Intent keywords
    intents = detect_intents(q)
    for intent in intents:
        if intent in INTENT_KWS:
            for kw in INTENT_KWS[intent]:
                if kw in q_lower:
                    keywords.append(kw)

    return list(set(keywords))


def is_role_specific_query(q: str) -> bool:
    """
    Check if query is asking about a specific role/rank

    Args:
        q: Query string

    Returns:
        True if query mentions specific role/rank
    """
    role = detect_role_from_query(q)
    rank = detect_rank_from_query(q)
    return role is not None or rank is not None


def decompose_query(llm, q: str, logger=None) -> List[str]:
    """Decompose complex query into 1-3 sub-queries using LLM"""
    prompt = f"""Bạn là trợ lý phân tích câu hỏi tiếng Việt.
Hãy tách câu hỏi phức tạp thành 1–3 tiểu câu hỏi ngắn gọn, mỗi dòng một mục, không thêm ký tự trang trí.
Câu hỏi: {q}
"""
    messages = [
        {"role": "system", "content": "Luôn trả lời tiếng Việt."},
        {"role": "user", "content": prompt},
    ]
    try:
        from core.model_initializer import call_llm_locked
    except ImportError:
        call_llm_locked = None
    if call_llm_locked is not None:
        out = call_llm_locked(
            llm,
            messages=messages,
            temperature=0.1,
            max_tokens=1200,
        )
    else:
        out = llm.create_chat_completion(
            messages=messages,
            temperature=0.1,
            max_tokens=1200,
        )
    text = out["choices"][0]["message"]["content"]
    subs = [normalize_text(s) for s in text.splitlines() if s.strip()]
    if logger:
        logger.step_debugging(f"Query decomposition: {subs[:3] if subs else [q]}")
    return subs[:3] if subs else [q]


# =============================================================================
#                    PHASE 5: QUERY ROUTING / PIPELINE CONFIG
# =============================================================================


def is_simple_query(q: str) -> bool:
    """
    Detect if query is simple (short, single intent, no complex conditions).

    Simple queries:
    - Short length (<= 100 chars)
    - Single question word
    - No conjunctions like "và", "hoặc", "nhưng"
    - No comparison words

    Args:
        q: Query string

    Returns:
        True if query is considered simple
    """
    q_lower = q.lower().strip()

    # Length-based heuristic
    if len(q) > 100:
        return False

    # Check for complex conjunctions
    complex_patterns = [
        " và ", " hoặc ", " nhưng ", " nếu ", " khi ",
        " so sánh ", " khác nhau ", " giống nhau ",
        " tất cả ", " liệt kê ", " chi tiết ",
    ]
    for pattern in complex_patterns:
        if pattern in q_lower:
            return False

    # Check word count
    words = q_lower.split()
    if len(words) > 15:
        return False

    # Multiple question marks indicate complex query
    if q.count("?") > 1:
        return False

    return True


def get_pipeline_config(query: str) -> dict:
    """
    Get pipeline configuration based on query complexity.

    Phase 5: Query routing for optimal performance.
    - Simple queries: fewer results, shorter responses
    - Complex queries: more results, longer responses

    Args:
        query: The user's query string

    Returns:
        Dict with pipeline configuration:
        - top_k: Number of chunks to retrieve
        - max_tokens: Max tokens for LLM response
        - use_reranker: Whether to use reranker
        - complexity: 'simple' or 'complex'

    Example:
        >>> config = get_pipeline_config("Giảng viên cần bằng gì?")
        >>> config
        {'top_k': 3, 'max_tokens': 400, 'use_reranker': True, 'complexity': 'simple'}
    """
    if is_simple_query(query):
        return {
            "top_k": 3,
            "max_tokens": 1200,
            "use_reranker": True,
            "complexity": "simple",
            # Simple/factoid queries lean more on lexical (BM25) match, so a
            # slightly lower FAISS weight. This is the complexity→alpha default;
            # a confident intent can override it via get_intent_aware_config.
            "alpha": 0.7,
        }
    else:
        return {
            "top_k": 5,
            "max_tokens": 1500,
            "use_reranker": True,
            "complexity": "complex",
            # Complex/multi-clause queries lean more on semantic (FAISS) match.
            "alpha": 0.85,
        }


# Intents that have real golden corpus coverage today. Only these may override
# the complexity-based retrieval config (red-team F6: technical/comparison have
# no corpus, so their per-intent search_config is dead and must not route).
_CORPUS_BACKED_INTENTS = frozenset({"legal", "definition", "general"})

# Override threshold sits ABOVE the classify threshold (0.2). A single common
# keyword scores 0.25, so routing on bare intent over-fires (red-team F5);
# require ~two keywords (>=0.5) before trusting the intent for retrieval tuning.
_INTENT_OVERRIDE_MIN_CONFIDENCE = 0.5


def get_intent_aware_config(query: str, classification=None) -> dict:
    """Complexity config, optionally overridden by a confident intent profile.

    Falls back to :func:`get_pipeline_config` (identical legacy behaviour) when
    no classification is passed, the confidence is below the override floor, or
    the intent has no golden corpus coverage. When it does override, alpha/top_k
    come from the SAME ClassificationResult used for template selection so the
    retrieval profile and prompt template cannot diverge (red-team F4).
    """
    config = get_pipeline_config(query)
    config["intent_override"] = False

    if classification is None:
        return config

    intent = getattr(classification, "intent", None)
    confidence = float(getattr(classification, "confidence", 0.0) or 0.0)
    search_config = getattr(classification, "search_config", None) or {}

    if (
        intent in _CORPUS_BACKED_INTENTS
        and confidence >= _INTENT_OVERRIDE_MIN_CONFIDENCE
        and ("alpha" in search_config or "top_k" in search_config)
    ):
        if "alpha" in search_config:
            config["alpha"] = search_config["alpha"]
        if "top_k" in search_config:
            config["top_k"] = search_config["top_k"]
        config["intent"] = intent
        config["intent_override"] = True

    return config


def should_use_selective_expansion(
    query: str,
    retry_reason: str = "",
    complexity: str = "",
) -> bool:
    """Return true only for hard cases that justify extra query variants."""
    if retry_reason and retry_reason != "high_confidence":
        return True
    if complexity == "complex":
        return True
    return not is_simple_query(query)


@lru_cache(maxsize=512)
def _cached_selective_query_variants(
    normalized_query: str,
    profile: str,
    model_key: str,
    max_variants: int,
) -> tuple[str, ...]:
    from core.rrf_fusion import generate_query_variants_rules

    variants = generate_query_variants_rules(normalized_query, max_variants=max_variants)
    out = []
    for variant in variants:
        safe_variant = escape_user_query(variant).strip()
        if safe_variant and safe_variant not in out:
            out.append(safe_variant)
    return tuple(out[:max(1, max_variants)])


def generate_selective_query_variants(
    query: str,
    profile: str = "rules",
    model_key: str = "rules",
    max_variants: int = 2,
) -> list[str]:
    """Generate cached, prompt-safe variants for selective retry search."""
    safe_query = escape_user_query(query).strip()
    normalized_query = normalize_text(safe_query).casefold().strip()
    max_variants = max(1, min(int(max_variants or 1), 2))
    return list(
        _cached_selective_query_variants(
            normalized_query, profile, model_key or "rules", max_variants
        )
    )

