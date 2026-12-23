"""Hallucination signal extraction — Phase 04 split from core.response_validator.

Two complementary signals:
  - assess_hallucination_score: token-overlap [0..1] (Phase 02 Cycle 2).
  - assess_hallucination_risk: hedging-phrase counter (low/medium/high).

Public-surface boundary: core.response_validator re-exports the names
listed in __all__ at the bottom.
"""

from __future__ import annotations

import re
from typing import Iterable


HALLUCINATION_PHRASES = [
    "co the la",
    "có thể là",
    "co le",
    "có lẽ",
    "theo toi biet",
    "theo tôi biết",
    "thong thuong",
    "thông thường",
    "mot cach tong quat",
    "một cách tổng quát",
    "noi chung",
    "nói chung",
    "thuong thi",
    "thường thì",
    "theo kinh nghiem",
    "theo kinh nghiệm",
]

NOT_FOUND_PHRASES = [
    "khong tim thay",
    "không tìm thấy",
    "khong co thong tin",
    "không có thông tin",
    "khong du can cu",
    "không đủ căn cứ",
    "khong tim thay trong tai lieu",
    "không tìm thấy trong tài liệu",
]

# Token-overlap calibration — golden pairs in
# tests/_fixtures/hallucination_golden_pairs keep FP/FN below 10% at
# threshold 0.5.
GROUNDEDNESS_THRESHOLD = 0.5
_VI_STOPWORDS = frozenset({
    "la", "va", "co", "cua", "cho", "voi", "tu", "den", "ve",
    "trong", "tren", "duoi", "se", "da", "dang", "khi", "nay",
    "do", "duoc", "phai", "can", "the", "moi", "cac", "nhung",
    "mot", "hai", "ba", "nhu", "ma", "thi", "neu", "vi", "boi",
    "hay", "hoac", "qua", "ra", "vao", "ngay", "nam", "thang",
    "le", "tai",
    "là", "và", "có", "của", "với", "từ", "đến", "về",
    "trên", "dưới", "sẽ", "đã", "đang", "này", "đó", "được",
    "phải", "cần", "thể", "mỗi", "mọi", "các", "những", "một",
    "như", "mà", "thì", "nếu", "vì", "bởi", "hoặc", "vào",
    "ngày", "năm", "tháng", "lễ", "tại", "lệ",
})
_TOKEN_RE = re.compile(r"\w+", re.UNICODE)

# Token-overlap groundedness is statistically unreliable below this many content
# tokens — a terse correct answer can share few tokens with the context purely by
# chance. Below the floor we do not let groundedness alone trigger a retry.
MIN_GROUNDEDNESS_TOKENS = 6


def _is_content_token(token: str) -> bool:
    """Keep words of length >= 3 (excluding stopwords) and any numeric token."""
    return (len(token) >= 3 or any(c.isdigit() for c in token)) and token not in _VI_STOPWORDS


def count_content_tokens(text: str) -> int:
    """Number of scoreable content tokens (len >= 3 or contains digit, not a
    stopword), citation markers stripped — the same basis
    assess_hallucination_score uses."""
    if not text:
        return 0
    cleaned = re.sub(r"\[\d+\]", " ", text)
    tokens = {t.lower() for t in _TOKEN_RE.findall(cleaned)}
    return sum(1 for t in tokens if _is_content_token(t))


def assess_hallucination_risk(response: str, context: str = "") -> str:
    """Hedging-phrase counter. Returns 'low' / 'medium' / 'high'."""
    response_lower = response.lower()
    phrase_count = sum(1 for p in HALLUCINATION_PHRASES if p in response_lower)
    if phrase_count >= 3:
        return "high"
    if phrase_count >= 1:
        return "medium"
    return "low"


def assess_hallucination_score(answer: str, context: str) -> float:
    """[0.0, 1.0] — 0 = fully grounded, 1 = nothing in answer is in context.

    Strips `[N]` citation markers before scoring (numeric markers add
    noise without informing groundedness). Keeps content tokens
    (length >= 3 or containing a digit, not in the Vietnamese stopword list).
    """
    if not answer or not context:
        return 0.0
    cleaned = re.sub(r"\[\d+\]", " ", answer)
    answer_tokens = {t.lower() for t in _TOKEN_RE.findall(cleaned)}
    context_tokens = {t.lower() for t in _TOKEN_RE.findall(context)}
    content = {t for t in answer_tokens if _is_content_token(t)}
    if not content:
        return 0.0
    grounded = content & context_tokens
    risk = 1.0 - (len(grounded) / len(content))
    return max(0.0, min(1.0, risk))


def is_not_found_response(response: str) -> bool:
    """True iff the response is a valid 'I couldn't find this in the docs' answer."""
    response_lower = response.lower()
    return any(phrase in response_lower for phrase in NOT_FOUND_PHRASES)


__all__ = [
    "GROUNDEDNESS_THRESHOLD",
    "MIN_GROUNDEDNESS_TOKENS",
    "HALLUCINATION_PHRASES",
    "NOT_FOUND_PHRASES",
    "assess_hallucination_risk",
    "assess_hallucination_score",
    "count_content_tokens",
    "is_not_found_response",
]
