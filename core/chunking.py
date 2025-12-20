"""
=============================================================================
                    CORE CHUNKING MODULE
                    RAG Vietnamese System - Học viện Hải quân
=============================================================================

Document chunking functions for legal Vietnamese documents.
Supports article-based and section-aware chunking strategies.
"""

import re
from typing import Dict, List, Optional

# Import from legal_utils
from utils.legal_utils import (
    RE_ANNEX,
    RE_ARTICLE,
    RE_SECTION,
    detect_role_rank_from_chunk,
    guess_role_from_text,
    normalize_legal_terms,
)

# Default chunk settings
DEFAULT_CHUNK_SIZE = 1200
DEFAULT_STRIDE = 200


def section_aware_chunks(
    text: str, max_len: int = DEFAULT_CHUNK_SIZE, stride: int = DEFAULT_STRIDE
) -> List[str]:
    """
    Chia văn bản theo section với sliding-window

    Args:
        text (str): Văn bản cần chia
        max_len (int): Độ dài tối đa của chunk
        stride (int): Bước trượt cho sliding window

    Returns:
        list: Danh sách các chunks
    """
    sections = []

    # Tìm các điểm bắt đầu section
    article_starts = [m.start() for m in RE_ARTICLE.finditer(text)]
    annex_starts = [m.start() for m in RE_ANNEX.finditer(text)]
    section_starts = [m.start() for m in RE_SECTION.finditer(text)]

    # Kết hợp tất cả điểm bắt đầu
    all_starts = sorted(
        set([0] + article_starts + annex_starts + section_starts + [len(text)])
    )

    # Chia theo section
    for i in range(len(all_starts) - 1):
        section_text = text[all_starts[i] : all_starts[i + 1]]

        # Sliding window trong mỗi section
        j = 0
        while j < len(section_text):
            chunk = section_text[j : j + max_len]
            sections.append(chunk)

            # Nếu đã hết section, break
            if len(section_text) - j <= max_len:
                break

            # Tiến tới vị trí tiếp theo
            j += max(1, max_len - stride)

    return sections


def legal_chunk_article_based(
    text: str, path: str, max_chars: int = DEFAULT_CHUNK_SIZE
) -> List[Dict]:
    """
    Article-based chunking để preserve legal structure.
    Mỗi Điều là một chunk riêng biệt, với role-rank detection cho filtering.

    Args:
        text: Document text
        path: Source file path
        max_chars: Maximum characters per chunk (reserved for future use)

    Returns:
        List of chunk dictionaries with text and metadata
    """
    _ = max_chars  # Reserved for future use

    normalized_text = text
    document_role = guess_role_from_text(normalized_text)

    # Tìm tất cả các Điều với line-based approach
    lines = normalized_text.split("\n")
    articles = []
    current_article = []

    for line in lines:
        line_stripped = line.strip()
        # Kiểm tra nếu dòng bắt đầu bằng "Điều [số]."
        if re.match(r"^Điều \d+\.", line_stripped):
            # Nếu đã có article trước đó, lưu lại
            if current_article:
                articles.append("\n".join(current_article))
            # Bắt đầu article mới
            current_article = [line_stripped]
        elif current_article:
            # Thêm dòng vào article hiện tại
            current_article.append(line_stripped)

    # Lưu article cuối cùng
    if current_article:
        articles.append("\n".join(current_article))

    chunks = []
    for order, article_text in enumerate(articles):
        article_text = article_text.strip()
        if len(article_text) > 50:  # Bỏ qua chunks quá ngắn
            # Extract article number và title
            article_match = re.match(r"Điều (\d+)\.\s*([^\n]*)", article_text)
            article_num = article_match.group(1) if article_match else str(order)
            article_title = article_match.group(2) if article_match else "Unknown"

            # Detect role và rank từ nội dung chunk
            chunk_role, chunk_rank = detect_role_rank_from_chunk(article_text)
            if chunk_role == "khac":
                chunk_role = document_role

            # Tạo metadata với role-rank để filtering
            meta = {
                "source": path,
                "order": order,
                "article_number": article_num,
                "article_title": article_title.strip(),
                "article_full": f"Điều {article_num}. {article_title.strip()}",
                "text": article_text,
                "chunk_type": "article",
                "role": chunk_role,
                "span_start": text.find(article_text[:50])
                if len(article_text) >= 50
                else text.find(article_text),
                "span_end": -1,
            }

            # Thêm rank nếu phát hiện được
            if chunk_rank != "khac":
                meta["rank"] = chunk_rank

            meta["span_end"] = (
                meta["span_start"] + len(article_text)
                if meta["span_start"] >= 0
                else -1
            )

            chunks.append({"text": article_text, "meta": meta})

    return chunks


def legal_chunk(
    text: str, path: str, max_chars: int = DEFAULT_CHUNK_SIZE
) -> List[Dict]:
    """
    Chia văn bản pháp quy với section-aware chunking và role metadata

    Args:
        text (str): Nội dung văn bản
        path (str): Đường dẫn file
        max_chars (int): Kích thước chunk tối đa

    Returns:
        list: Danh sách chunks với metadata đầy đủ
    """
    # Chuẩn hóa thuật ngữ
    normalized_text = normalize_legal_terms(text)

    # Phát hiện role chính của tài liệu
    document_role = guess_role_from_text(normalized_text)

    # Chia theo section-aware
    chunks_text = section_aware_chunks(normalized_text, max_len=max_chars, stride=200)

    chunks = []
    for order, chunk_text in enumerate(chunks_text):
        # Detect role và rank từ chunk
        chunk_role, chunk_rank = detect_role_rank_from_chunk(chunk_text)
        if chunk_role == "khac":
            chunk_role = document_role

        # Extract article info if present
        article_match = re.search(r"Điều (\d+)\.\s*([^\n]*)", chunk_text)
        article_num = article_match.group(1) if article_match else None
        article_title = article_match.group(2) if article_match else None

        # Tạo metadata
        meta = {
            "source": path,
            "order": order,
            "role": chunk_role,
            "chunk_type": "section",
            "span_start": text.find(chunk_text[:50]) if len(chunk_text) >= 50 else 0,
        }

        # Thêm article info nếu có
        if article_num:
            meta["article_number"] = article_num
            meta["article_title"] = article_title.strip() if article_title else ""
            meta["article_full"] = f"Điều {article_num}. {meta['article_title']}"

        # Thêm rank nếu phát hiện được
        if chunk_rank != "khac":
            meta["rank"] = chunk_rank

        meta["span_end"] = meta["span_start"] + len(chunk_text)

        chunks.append({"text": chunk_text, "meta": meta})

    return chunks


def simple_chunk(
    text: str, path: str, chunk_size: int = DEFAULT_CHUNK_SIZE, overlap: int = 100
) -> List[Dict]:
    """
    Simple sliding window chunking (fallback method)

    Args:
        text: Document text
        path: Source file path
        chunk_size: Characters per chunk
        overlap: Overlap between chunks

    Returns:
        List of chunk dictionaries
    """
    chunks = []
    start = 0
    order = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk_text = text[start:end]

        if len(chunk_text.strip()) > 20:  # Skip very short chunks
            chunks.append(
                {
                    "text": chunk_text,
                    "meta": {
                        "source": path,
                        "order": order,
                        "chunk_type": "simple",
                        "span_start": start,
                        "span_end": end,
                    },
                }
            )
            order += 1

        start += chunk_size - overlap
        if start >= len(text):
            break

    return chunks
