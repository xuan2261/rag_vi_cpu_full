"""Common Vietnamese test queries grouped by intent / scenario."""

LEGAL_QUERIES = [
    "Điều 9.3a quy định gì về điều kiện tham dự thi học phần?",
    "Trưởng khoa có quyền hạn gì theo quy chế?",
    "Giảng viên mới phải tập sự bao lâu?",
    "Quy định về xếp loại học lực sinh viên?",
]

FACTUAL_QUERIES = [
    "Học viện Hải quân được thành lập năm nào?",
    "Phó hiệu trưởng phụ trách đào tạo là ai?",
    "Số lượng khoa chuyên ngành hiện tại?",
]

AMBIGUOUS_QUERIES = [
    "Cho tôi biết về khoa.",
    "Quy định ở đâu?",
    "Tôi muốn hỏi về điều này.",
]

OUT_OF_SCOPE_QUERIES = [
    "Thời tiết hôm nay thế nào?",
    "Công thức nấu phở bò?",
    "Giá vàng SJC hiện tại?",
]

ALL_QUERIES = (
    LEGAL_QUERIES
    + FACTUAL_QUERIES
    + AMBIGUOUS_QUERIES
    + OUT_OF_SCOPE_QUERIES
)
