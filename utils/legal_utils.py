"""
=============================================================================
                    LEGAL UTILITIES - CONSTANTS AND PATTERNS
                    HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================

Legal-specific constants, patterns, and utilities for Vietnamese legal documents.
"""

import re

# =============================================================================
#                    REGEX PATTERNS FOR LEGAL STRUCTURE
# =============================================================================

# Regex patterns for section detection
RE_ARTICLE = re.compile(r"(?m)^Điều\s+(\d+[a-zA-Z]?)\s*[.:]")
RE_ANNEX = re.compile(r"(?m)^Phụ lục\s+([IVXLC]+)", re.IGNORECASE)
RE_SECTION = re.compile(r"(?m)^(Chương|Mục)\s+([IVXLC]+|\d+)\b", re.IGNORECASE)

# Legal structure nodes for query expansion
NEONODES = ["Điều", "Khoản", "Điểm", "Phụ lục", "Chương"]

# =============================================================================
#                    ROLE AND RANK PATTERNS
# =============================================================================

# Role mapping from document content
ROLE_HINTS = {
    "giảng viên": "giang_vien",
    "giảng dạy": "giang_vien",
    "nhà giáo": "giang_vien",
    "giáo viên": "giang_vien",
    "phụ lục iii": "giang_vien",
    "nghiên cứu viên": "nghien_cuu",
    "nghiên cứu": "nghien_cuu",
    "ncv": "nghien_cuu",
    "khoa học": "nghien_cuu",
    "kỹ sư": "ky_su",
    "kỹ thuật": "ky_su",
    "công nghệ": "ky_su",
}

# Role keywords for query detection
ROLE_KEYWORDS = {
    "giang_vien": ["giảng viên", "giảng dạy", "giáo viên", "giáo sư", "phó giáo sư"],
    "nghien_cuu": ["nghiên cứu viên", "ncv", "nghiên cứu", "khoa học"],
    "ky_su": ["kỹ sư", "kỹ thuật", "công nghệ"],
}

# ENHANCED: Exact patterns for role-rank detection
# NOTE: Thứ tự patterns quan trọng - patterns cụ thể hơn phải đứng trước
EXACT_ROLE_RANK_PATTERNS = {
    # GIẢNG VIÊN CAO CẤP (bao gồm cả giáo viên cao cấp)
    ("giang_vien", "cao_cap"): [
        r"giảng viên cao cấp",
        r"ngạch cao cấp \(giảng viên\)",
        r"Điều \d+\.\s*Giảng viên cao cấp",
        r"giảng viên hạng I\b",  # Giảng viên hạng I = cao cấp
        r"giáo viên cao cấp",
        r"giáo viên hạng I\b",
    ],
    # GIẢNG VIÊN CHÍNH (bao gồm cả giáo viên chính)
    ("giang_vien", "chinh"): [
        r"giảng viên chính",
        r"ngạch chính \(giảng viên\)",
        r"Điều \d+\.\s*Giảng viên chính",
        r"giảng viên hạng II\b",  # Giảng viên hạng II = chính
        r"giáo viên chính",
        r"giáo viên hạng II\b",
    ],
    # NGHIÊN CỨU VIÊN CAO CẤP
    ("nghien_cuu", "cao_cap"): [
        r"nghiên cứu viên cao cấp",
        r"ngạch cao cấp \(nghiên cứu viên\)",
        r"Điều \d+\.\s*Nghiên cứu viên cao cấp",
        r"nghiên cứu viên hạng I\b",
    ],
    # NGHIÊN CỨU VIÊN CHÍNH
    ("nghien_cuu", "chinh"): [
        r"nghiên cứu viên chính",
        r"ngạch chính \(nghiên cứu viên\)",
        r"Điều \d+\.\s*Nghiên cứu viên chính",
        r"nghiên cứu viên hạng II\b",
    ],
    # KỸ SƯ CAO CẤP
    ("ky_su", "cao_cap"): [
        r"kỹ sư cao cấp",
        r"ngạch cao cấp \(kỹ sư\)",
        r"Điều \d+\.\s*Kỹ sư cao cấp",
        r"kỹ sư hạng I\b",
    ],
    # KỸ SƯ CHÍNH
    ("ky_su", "chinh"): [
        r"kỹ sư chính",
        r"ngạch chính \(kỹ sư\)",
        r"Điều \d+\.\s*Kỹ sư chính",
        r"kỹ sư hạng II\b",
    ],
}

# =============================================================================
#                    INTENT KEYWORDS FOR QUERY EXPANSION
# =============================================================================

# Intent-based keywords for query expansion
INTENT_KWS = {
    "dieu_kien": [
        "điều kiện",
        "yêu cầu tối thiểu",
        "tiêu chuẩn cần có",
        "cần có",
        "phải có",
    ],
    "ngoai_ngu": ["ngoại ngữ", "bậc", "khung 6 bậc", "trình độ ngoại ngữ"],
    "quy_trinh": ["quy trình", "thủ tục", "xét duyệt", "hồ sơ", "đăng ký"],
    "thoi_gian": ["thời gian", "năm", "tối thiểu", "kinh nghiệm"],
    "bang_cap": ["bằng cấp", "thạc sĩ", "tiến sĩ", "chuyên khoa"],
}

# =============================================================================
#                    TERM NORMALIZATION
# =============================================================================

# Term normalization mapping
TERM_NORMALIZATION = {
    "giảng viên chính": "ngạch chính (giảng viên)",
    "giảng viên cao cấp": "ngạch cao cấp (giảng viên)",
    "nghiên cứu viên chính": "ngạch chính (nghiên cứu viên)",
    "nghiên cứu viên cao cấp": "ngạch cao cấp (nghiên cứu viên)",
}

# =============================================================================
#                    HELPER FUNCTIONS
# =============================================================================


def normalize_legal_terms(text: str) -> str:
    """
    Normalize legal terms in text

    Args:
        text: Input text

    Returns:
        Text with normalized legal terms
    """
    normalized = text
    for wrong, correct in TERM_NORMALIZATION.items():
        normalized = normalized.replace(wrong, correct)
    return normalized


def detect_intents(query: str) -> list:
    """
    Detect intents from query for better expansion

    Args:
        query: User query

    Returns:
        List of detected intents
    """
    intents = []
    q_lower = query.lower()

    for intent, keywords in INTENT_KWS.items():
        if any(kw in q_lower for kw in keywords):
            intents.append(intent)

    return intents


def guess_role_from_text(text: str) -> str:
    """
    Detect role from document content

    Args:
        text: Document text

    Returns:
        Detected role (giang_vien/nghien_cuu/ky_su/khac)
    """
    text_lower = text.lower()

    # Check by priority order
    for hint, role in ROLE_HINTS.items():
        if hint in text_lower:
            return role

    return "khac"


# "chính" is a rank only as a suffix of a job title, not in "chính trị",
# "tài chính", "học kì chính", "chính quy"...
_RANK_CHINH_RE = re.compile(
    r"(?<!tài )(?<!hành )(?<!kì )(?<!kỳ )(?<!lần )\bchính\b"
    r"(?!\s+(?:trị|quy|khóa|khoá|sách|phủ|thức|xác|đáng|uỷ|ủy|là))"
)


def rank_from_title(title: str) -> str:
    """Rank of any job title: 'cao_cap', 'chinh' or 'khac'. No title list needed."""
    low = (title or "").lower()
    if re.search(r"\bcao cấp\b|\bhạng i\b", low):
        return "cao_cap"
    if _RANK_CHINH_RE.search(low) or re.search(r"\bhạng ii\b", low):
        return "chinh"
    return "khac"


def detect_role_and_rank_from_query(q: str) -> tuple:
    """
    Detect role and rank from user query.
    Returns: (role, rank)
    """
    q_lower = q.lower()

    # Naming both ranks means comparing them: no single role/rank to prefer.
    if re.search(r"\bcao cấp\b", q_lower) and _RANK_CHINH_RE.search(q_lower):
        return (None, None)

    # Check exact patterns first
    priority_order = [
        ("giang_vien", "cao_cap"),
        ("nghien_cuu", "cao_cap"),
        ("ky_su", "cao_cap"),
        ("giang_vien", "chinh"),
        ("nghien_cuu", "chinh"),
        ("ky_su", "chinh"),
    ]

    for role_rank in priority_order:
        if role_rank in EXACT_ROLE_RANK_PATTERNS:
            patterns = EXACT_ROLE_RANK_PATTERNS[role_rank]
            for pattern in patterns:
                if re.search(pattern, q_lower, re.IGNORECASE):
                    return role_rank

    # Fallback to general detection
    role = None
    for r, keywords in ROLE_KEYWORDS.items():
        if any(kw in q_lower for kw in keywords):
            role = r
            break

    rank = rank_from_title(q_lower)
    rank = None if rank == "khac" else rank
    if rank is not None:
        pass
    elif any(kw in q_lower for kw in ["khởi đầu", "khời đầu", "khơi đầu", "khỏi đầu"]):
        rank = "khoi_dau"
    elif role is not None and re.search(r"\b(tập sự|mới)\b", q_lower):
        rank = "khoi_dau"

    return (role, rank)


def detect_role_from_chunk(text: str) -> str:
    """
    Detect role based on chunk content instead of full document

    Args:
        text: Chunk text

    Returns:
        Detected role
    """
    t = text.lower()
    for k, v in ROLE_HINTS.items():
        if k in t:
            return v

    return "khac"


def detect_role_rank_from_chunk(text: str) -> tuple:
    """
    Enhanced role-rank detection using exact patterns

    NOTE: Must check "cao_cap" patterns BEFORE "chinh" to avoid mismatches

    Args:
        text: Chunk text

    Returns:
        (role, rank) tuple
    """
    text_lower = text.lower()

    # IMPORTANT: Check "cao_cap" patterns before "chinh" to avoid mismatch
    # Example: "Giảng viên cao cấp" should not match with "chinh"
    priority_order = [
        # Cao cấp patterns (check first)
        ("giang_vien", "cao_cap"),
        ("nghien_cuu", "cao_cap"),
        ("ky_su", "cao_cap"),
        # Chính patterns (check after)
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

    # Detect rank - IMPORTANT: Check "cao cấp" before "chính"
    # Use specific patterns to avoid false positives from "chính trị", "chính sách"
    rank = "khac"
    if (
        "cao cấp" in text_lower
        or "ngạch cao cấp" in text_lower
        or "hạng i" in text_lower
    ):
        rank = "cao_cap"
    elif (
        "ngạch chính" in text_lower
        or "hạng ii" in text_lower
        or re.search(r"(giảng viên|giáo viên|nghiên cứu viên|kỹ sư)\s+chính", text_lower)
    ):
        rank = "chinh"
    elif role != "khac":
        # Has a known role but NO explicit rank modifier → khởi đầu (entry-level)
        # E.g. "Giảng viên trường cao đẳng" (Điều 25) = ngạch khởi đầu
        rank = "khoi_dau"

    return (role, rank)
