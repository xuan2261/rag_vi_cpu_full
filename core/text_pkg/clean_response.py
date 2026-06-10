"""LLM response sanitiser (Phase 04 split from core.text_processing).

Strips thinking blocks, echo prefixes, English filler, hallucinated
article references, meta-text and code blocks, then runs the same
placeholder-citation / standalone-citation merging passes the streaming
orchestrator uses. Pure function over (text, question, ctx_articles).
"""

from __future__ import annotations

import re
from typing import List, Optional

from core.text_pkg.internals import (
    _clamp_out_of_range_citations,
    _compact_list_heavy_answer,
    _drop_irrelevant_object_lines,
    _merge_standalone_citation_lines,
    _normalize_placeholder_citations,
)


def clean_response_text(
    text: str,
    question: Optional[str] = None,
    ctx_articles: Optional[List[str]] = None,
    num_passages: int = 0,
) -> str:
    """
    Làm sạch và chuẩn hóa text response để tránh các lỗi thuật ngữ
    và đảm bảo tuân thủ prompt requirements

    Args:
        text: Raw response from LLM
        question: Original question for echo detection/stripping
        ctx_articles: List of article titles from passages for hallucination check
        num_passages: Number of available source passages. When > 0, out-of-range
            citation refs (e.g. [7] with only 3 sources) are clamped into [1, n] so
            the synchronous path matches the streaming orchestrator's clamping.

    Returns:
        Cleaned and normalized text
    """
    if not text:
        return text

    # === Strip thinking block (Qwen3, DeepSeek, etc.) ===
    # Xu ly ca block co noi dung va block rong — DAT TRUOC moi regex khac
    # vi thinking content co the match meta_patterns → gay false positive
    text = re.sub(r'<think>.*?</think>\s*', '', text, flags=re.DOTALL)
    # Xu ly truong hop <think> mo nhung khong dong (bi cat boi max_tokens)
    text = re.sub(r'<think>.*$', '', text, flags=re.DOTALL)

    # === Strip echo prefix (model repeats question at answer start) ===
    if question:
        q_norm = question.strip().rstrip('?').strip()
        if q_norm and text.strip().lower().startswith(q_norm.lower()):
            text = text.strip()[len(q_norm):].lstrip('?\n :').strip()

    # === Strip English filler words in Vietnamese answers ===
    text = re.sub(
        r'\b(Specifically|However|Moreover|Furthermore|Additionally|In particular)\b[,.]?\s*',
        '', text
    )

    # === Strip hallucinated article references (Điều N not in passages) ===
    if ctx_articles:
        valid_nums = set()
        for art in ctx_articles:
            for m in re.findall(r'Điều\s+(\d+)', str(art)):
                valid_nums.add(int(m))
        if valid_nums:
            def _replace_hallucinated(m):
                num = int(m.group(1))
                if num not in valid_nums:
                    return ''  # strip hallucinated reference
                return m.group(0)
            text = re.sub(r'(?:theo |tại )?Điều\s+(\d+)\.?\s*', _replace_hallucinated, text)

    # ===== PROMPT COMPLIANCE ENFORCEMENT =====

    # 1. Remove meta-text patterns (LLM thường thêm những câu này)
    meta_patterns = [
        # Opening meta-text - catch all "Dựa trên..." variants
        r"^(Để trả lời|Tôi sẽ|Tôi có thể|Dưới đây là|Câu trả lời là|Theo tài liệu|Dựa vào|Căn cứ vào).*?\n",
        r"^Dựa trên.*?\n",  # Catch all: "Dựa trên ngữ cảnh...", "Dựa trên tham khảo...", etc.
        r"^Theo.*?được cung cấp.*?\n",
        r"^Để trả lời.*?như sau:?\s*\n",
        r"^Theo thông tin.*?\n",
        # Closing meta-text / trailing filler
        r"(Hy vọng.*?giúp ích|Nếu bạn cần.*?thêm|Vui lòng.*?thêm|Chúc.*?may mắn).*?$",
        r"Nếu có thêm thông tin.*?bổ sung.*?$",
        r"Nếu cần thêm.*?liên hệ.*?$",
        r"Điều kiện cụ thể (sẽ|có thể).*?$",
        r"Tùy thuộc vào.*?$",
        # Trailing filler / unnecessary disclaimers
        r"Nếu thông tin còn thiếu.*?$",
        r"[Cc]ần kiểm chứng thêm.*?$",
        r"[Cc]ần liên hệ.*?cơ quan.*?$",
        # "Lưu ý" sections that are not from source documents
        r"\n+#{0,3}\s*Lưu ý:?\s*\n([-•*]\s*(Nếu|Cần|Các|Tùy|Điều kiện).*?\n?)+$",
    ]

    cleaned_text = text
    for pattern in meta_patterns:
        cleaned_text = re.sub(
            pattern, "", cleaned_text, flags=re.MULTILINE | re.IGNORECASE
        )

    # 2. Remove code blocks (không được sử dụng theo prompt)
    cleaned_text = re.sub(r"```.*?```", "", cleaned_text, flags=re.DOTALL)
    cleaned_text = re.sub(r"`[^`]+`", "", cleaned_text)  # inline code

    # 3. Word limit enforcement removed - max_tokens already controls output length
    # Previously truncated to 200 words which cut off detailed answers

    # 4. Remove excessive formatting
    cleaned_text = re.sub(r"\*{3,}", "**", cleaned_text)  # Max 2 stars

    # ===== THUẬT NGỮ CORRECTIONS =====
    corrections = {
        "Thời gạch đầu dòng": "Thời gian công tác",
        "thời gạch đầu dòng": "thời gian công tác",
        "Thời gian gạch đầu dòng": "Thời gian công tác",
        "thời gian gạch đầu dòng": "thời gian công tác",
        "Kinh nghiệm gạch đầu dòng": "Kinh nghiệm công tác",
        "kinh nghiệm gạch đầu dòng": "kinh nghiệm công tác",
        "Năm gạch đầu dòng": "Năm kinh nghiệm",
        "năm gạch đầu dòng": "năm kinh nghiệm",
        "Bằng gạch đầu dòng": "Bằng cấp",
        "bằng gạch đầu dòng": "bằng cấp",
        "Học vị gạch đầu dòng": "Học vị",
        "học vị gạch đầu dòng": "học vị",
        "Chức danh gạch đầu dòng": "Chức danh",
        "chức danh gạch đầu dòng": "chức danh",
        "Điều kiện gạch đầu dòng": "Điều kiện",
        "điều kiện gạch đầu dòng": "điều kiện",
        "Yêu cầu gạch đầu dòng": "Yêu cầu",
        "yêu cầu gạch đầu dòng": "yêu cầu",
        "Tiêu chuẩn gạch đầu dòng": "Tiêu chuẩn",
        "tiêu chuẩn gạch đầu dòng": "tiêu chuẩn",
    }

    for wrong, correct in corrections.items():
        cleaned_text = cleaned_text.replace(wrong, correct)

    # ===== TEXT NORMALIZATION =====
    # IMPORTANT: Only collapse horizontal whitespace, NOT newlines
    cleaned_text = re.sub(r"[^\S\n]+", " ", cleaned_text)
    cleaned_text = re.sub(r"\n\s*\n\s*\n+", "\n\n", cleaned_text)

    # Ensure bullet points are on separate lines
    cleaned_text = re.sub(r"([^\n])(\s*•)", r"\1\n•", cleaned_text)
    cleaned_text = _normalize_placeholder_citations(
        cleaned_text, num_passages=num_passages, actions=None
    )
    if num_passages > 0:
        cleaned_text = _clamp_out_of_range_citations(
            cleaned_text, context=None, num_passages=num_passages, actions=None
        )
    cleaned_text = _merge_standalone_citation_lines(cleaned_text)
    cleaned_text = _drop_irrelevant_object_lines(cleaned_text, question)
    cleaned_text = _compact_list_heavy_answer(cleaned_text)

    # Remove leading/trailing whitespace on each line
    lines = [line.strip() for line in cleaned_text.split("\n")]
    cleaned_text = "\n".join(lines)

    return cleaned_text.strip()

__all__ = ["clean_response_text"]
