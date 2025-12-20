"""
Constants và patterns cho hệ thống RAG tiếng Việt
"""

import re

# =============================================================================
#                    REGEX PATTERNS CHO SECTION DETECTION
# =============================================================================

RE_ARTICLE = re.compile(r"(?m)^Điều\s+(\d+)\.")
RE_ANNEX = re.compile(r"(?m)^Phụ lục\s+([IVXLC]+)", re.IGNORECASE)
RE_SECTION = re.compile(r"(?m)^(Chương|Mục)\s+(\d+)")

# =============================================================================
#                    ROLE MAPPING TỪ NỘI DUNG VĂN BẢN
# =============================================================================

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

# =============================================================================
#                    LEGAL STRUCTURE NODES
# =============================================================================

NEONODES = ["Điều", "Khoản", "Điểm", "Phụ lục", "Chương"]

# =============================================================================
#                    INTENT-BASED KEYWORDS
# =============================================================================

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
    "bang_cap": ["bằng cấp", "thạc sĩ", "tiến sĩ", "chuyên khoa", "tốt nghiệp"],
}

# =============================================================================
#                    CHUẨN HÓA THUẬT NGỮ
# =============================================================================

TERM_NORMALIZATION = {
    "giảng viên chính": "ngạch chính (giảng viên)",
    "giảng viên cao cấp": "ngạch cao cấp (giảng viên)",
    "nghiên cứu viên chính": "ngạch chính (nghiên cứu viên)",
    "nghiên cứu viên cao cấp": "ngạch cao cấp (nghiên cứu viên)",
}

# =============================================================================
#                    EXACT PATTERNS FOR ROLE-RANK DETECTION
# =============================================================================

# LƯU Ý: Thứ tự patterns quan trọng - patterns cụ thể hơn phải đứng trước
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
#                    ROLE KEYWORDS FOR QUERY DETECTION
# =============================================================================

ROLE_KEYWORDS = {
    "giang_vien": [
        "giảng viên",
        "giang vien",
        "giảng dạy",
        "giang day",
        "nhà giáo",
        "nha giao",
        "giáo viên",
        "giao vien",
    ],
    "nghien_cuu": [
        "nghiên cứu viên",
        "nghien cuu vien",
        "nghiên cứu",
        "nghien cuu",
        "ncv",
    ],
    "ky_su": ["kỹ sư", "ky su", "kỹ thuật viên", "ky thuat vien"],
}
