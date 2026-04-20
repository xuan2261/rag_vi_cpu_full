"""
=============================================================================
                    CORE TEXT PROCESSING MODULE
                    RAG Vietnamese System - Học viện Hải quân
=============================================================================

Text processing functions for normalization, tokenization, and cleaning.
These functions are stateless and can be safely imported anywhere.
"""

import re
from typing import List, Optional


def normalize_text(t: str) -> str:
    """
    Chuẩn hóa văn bản: loại bỏ khoảng trắng thừa, ký tự đặc biệt

    Args:
        t (str): Văn bản cần chuẩn hóa

    Returns:
        str: Văn bản đã được chuẩn hóa
    """
    if not t:
        return ""
    t = t.replace("\u00a0", " ").strip()  # Thay thế non-breaking space
    t = re.sub(r"\s+", " ", t)  # Gộp nhiều khoảng trắng thành 1
    return t


def tokenize_vi(s: str) -> List[str]:
    """
    Tokenize văn bản tiếng Việt thành các từ

    Args:
        s (str): Văn bản cần tokenize

    Returns:
        list: Danh sách các từ đã được lowercase
    """
    return re.findall(r"\w+", (s or "").lower(), flags=re.UNICODE)


def clean_response_text(text: str, question: Optional[str] = None, ctx_articles: Optional[List[str]] = None) -> str:
    """
    Làm sạch và chuẩn hóa text response để tránh các lỗi thuật ngữ
    và đảm bảo tuân thủ prompt requirements

    Args:
        text: Raw response from LLM
        question: Original question for echo detection/stripping
        ctx_articles: List of article titles from passages for hallucination check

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

    # Remove leading/trailing whitespace on each line
    lines = [line.strip() for line in cleaned_text.split("\n")]
    cleaned_text = "\n".join(lines)

    return cleaned_text.strip()


def estimate_tokens(text: str) -> int:
    """
    Ước tính số tokens trong text (rough estimate)

    Args:
        text: Input text

    Returns:
        Estimated token count
    """
    if not text:
        return 0
    # Rough estimate: 1 token ≈ 4 characters for Vietnamese
    return len(text) // 4


def format_context_with_token_limit(
    ctx_items: List[dict], max_tokens: int = 2000
) -> str:
    """
    Format context items with token limit

    Args:
        ctx_items: List of context items with 'text' and 'meta'
        max_tokens: Maximum tokens allowed

    Returns:
        Formatted context string
    """
    MAX_PASSAGE_CHARS = 3000  # Truncate each passage (aligned with config MAX_PASSAGE_CHARS)
    result = []
    total_tokens = 0

    for i, item in enumerate(ctx_items, 1):
        text = item.get("text", "")
        # Truncate long passages
        if len(text) > MAX_PASSAGE_CHARS:
            text = text[:MAX_PASSAGE_CHARS] + "..."
        meta = item.get("meta", {})
        source = meta.get("source", "unknown")

        chunk_text = f"[{i}] {text}\n(Nguồn: {source})\n"
        chunk_tokens = estimate_tokens(chunk_text)

        if total_tokens + chunk_tokens > max_tokens:
            break

        result.append(chunk_text)
        total_tokens += chunk_tokens

    return "\n".join(result)


def nice_title(source: str) -> str:
    """
    Extract nice title from source path

    Args:
        source: File path or source string

    Returns:
        Clean title string
    """
    if not source:
        return "Unknown"
    # Remove path and extension
    import os

    name = os.path.basename(source)
    name = os.path.splitext(name)[0]
    # Replace underscores with spaces
    name = name.replace("_", " ").replace("-", " ")
    return name.title()
