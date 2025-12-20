"""
Detection functions cho hệ thống RAG tiếng Việt
- Role detection (giảng viên, nghiên cứu viên, kỹ sư)
- Rank detection (chính, cao cấp)
- Intent detection
"""

import re

from .constants import (
    EXACT_ROLE_RANK_PATTERNS,
    INTENT_KWS,
    RE_ANNEX,
    RE_ARTICLE,
    ROLE_HINTS,
    TERM_NORMALIZATION,
)


def guess_role_from_text(text: str) -> str:
    """
    Phát hiện role từ nội dung văn bản

    Args:
        text (str): Nội dung văn bản

    Returns:
        str: Role được phát hiện (giang_vien/nghien_cuu/ky_su/khac)
    """
    text_lower = text.lower()

    # Kiểm tra theo thứ tự ưu tiên
    for hint, role in ROLE_HINTS.items():
        if hint in text_lower:
            return role

    return "khac"


def detect_role_from_chunk(text: str) -> str:
    """Phát hiện role dựa trên nội dung từng chunk thay vì toàn document"""
    t = text.lower()
    for k, v in ROLE_HINTS.items():
        if k in t:
            return v

    # Role detection theo section structure
    article_match = RE_ARTICLE.search(text)
    if article_match:
        art = article_match.group(1)
        if art in {"10", "11", "12"}:
            return "nghien_cuu"
    annex_match = RE_ANNEX.search(text)
    if annex_match:
        roman = annex_match.group(1).upper()
        if roman == "III":
            return "giang_vien"
    return "khac"


def detect_intents(query: str) -> list:
    """Detect intents from query for better expansion"""
    intents = []
    q_lower = query.lower()

    for intent, keywords in INTENT_KWS.items():
        if any(kw in q_lower for kw in keywords):
            intents.append(intent)

    return intents


def detect_role_rank_from_chunk(text: str) -> tuple:
    """
    Enhanced role-rank detection using exact patterns
    Returns: (role, rank) tuple

    LƯU Ý: Phải kiểm tra "cao cấp" TRƯỚC "chính" để tránh match sai
    """
    text_lower = text.lower()

    # QUAN TRỌNG: Kiểm tra patterns "cao_cap" trước "chinh" để tránh match sai
    # VD: "Giảng viên cao cấp" không nên match với "chinh"
    priority_order = [
        # Cao cấp patterns (kiểm tra trước)
        ("giang_vien", "cao_cap"),
        ("nghien_cuu", "cao_cap"),
        ("ky_su", "cao_cap"),
        # Chính patterns (kiểm tra sau)
        ("giang_vien", "chinh"),
        ("nghien_cuu", "chinh"),
        ("ky_su", "chinh"),
    ]

    for role_rank in priority_order:
        if role_rank in EXACT_ROLE_RANK_PATTERNS:
            patterns = EXACT_ROLE_RANK_PATTERNS[role_rank]
            for pattern in patterns:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    return role_rank

    # Fallback to basic role detection + rank detection
    role = detect_role_from_chunk(text)

    # Detect rank - QUAN TRỌNG: Kiểm tra "cao cấp" trước "chính"
    rank = "khac"
    if (
        "cao cấp" in text_lower
        or "ngạch cao cấp" in text_lower
        or "hạng i" in text_lower
    ):
        rank = "cao_cap"
    elif (
        "chính" in text_lower or "ngạch chính" in text_lower or "hạng ii" in text_lower
    ):
        rank = "chinh"

    return (role, rank)


def normalize_legal_terms(text: str) -> str:
    """
    Chuẩn hóa các thuật ngữ pháp quy

    Args:
        text (str): Văn bản gốc

    Returns:
        str: Văn bản đã chuẩn hóa
    """
    normalized = text
    for old_term, new_term in TERM_NORMALIZATION.items():
        normalized = re.sub(
            re.escape(old_term), new_term, normalized, flags=re.IGNORECASE
        )

    return normalized
