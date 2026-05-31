"""
=============================================================================
                    CORE CHUNKING MODULE
                    RAG Vietnamese System - Học viện Hải quân
=============================================================================

Document chunking functions for legal Vietnamese documents.
Supports article-based and section-aware chunking strategies.
"""

import re
from pathlib import PurePath, PureWindowsPath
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


def get_chunk_search_text(chunk: Dict) -> str:
    """Return enriched indexing text when present, else legacy raw text."""
    return chunk.get("index_text") or chunk.get("text", "")


def get_chunk_rerank_text(chunk: Dict, use_contextual: bool = False) -> str:
    """Return reranker text; raw text stays default to avoid metadata overweight."""
    if use_contextual:
        return get_chunk_search_text(chunk)
    return chunk.get("text", "")


def apply_contextual_index_texts(chunks: List[Dict], kb: str, enabled: bool) -> List[str]:
    """Optionally enrich chunks and return texts used for embedding/BM25."""
    if enabled:
        for chunk in chunks:
            chunk["index_text"] = build_contextual_index_text(chunk, kb=kb)
    return [get_chunk_search_text(chunk) for chunk in chunks]


def build_contextual_index_text(chunk: Dict, kb: str = "") -> str:
    """Build concise retrieval-only text while preserving raw chunk text."""
    meta = chunk.get("meta", {})
    context_lines = []
    if kb:
        context_lines.append(f"KB: {_clean_header_value(kb)}")

    source = _source_basename(str(meta.get("source", "")))
    if source:
        context_lines.append(f"Tài liệu: {source}")

    article = meta.get("article_full") or meta.get("article") or meta.get("article_title")
    if article:
        context_lines.append(f"Điều: {_clean_header_value(str(article))}")

    role = meta.get("role")
    if role and role != "khac":
        context_lines.append(f"Đối tượng: {_clean_header_value(str(role))}")

    rank = meta.get("rank")
    if rank and rank != "khac":
        context_lines.append(f"Hạng: {_clean_header_value(str(rank))}")

    sub_chunk = meta.get("sub_chunk")
    if sub_chunk:
        context_lines.append(f"Phần: {_clean_header_value(str(sub_chunk))}")

    lines = ["Nội dung:", chunk.get("text", "")]
    if context_lines:
        lines.extend(["", "Ngữ cảnh:"])
        lines.extend(context_lines)
    return "\n".join(lines)


def _source_basename(source: str) -> str:
    if not source:
        return ""
    return PureWindowsPath(source).name or PurePath(source).name


def _clean_header_value(value: str) -> str:
    return re.sub(r"[\r\n\t]+", " ", value).strip()[:180]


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
    normalized_text = text
    document_role = guess_role_from_text(normalized_text)

    # Tìm tất cả các Điều với line-based approach
    lines = normalized_text.split("\n")
    articles = []
    current_article = []

    for line in lines:
        line_stripped = line.strip()
        if re.match(r"^Điều \d+\.", line_stripped):
            if current_article:
                articles.append("\n".join(current_article))
            current_article = [line_stripped]
        elif current_article:
            current_article.append(line_stripped)

    if current_article:
        articles.append("\n".join(current_article))

    chunks = []
    for order, article_text in enumerate(articles):
        article_text = article_text.strip()
        if len(article_text) > 50:
            article_match = re.match(r"Điều (\d+)\.\s*([^\n]*)", article_text)
            article_num = article_match.group(1) if article_match else str(order)
            article_title = article_match.group(2) if article_match else "Unknown"
            article_full_str = f"Điều {article_num}. {article_title.strip()}"

            # Detect role/rank from TITLE first (more precise),
            # fallback to full text only if title is ambiguous.
            title_role, title_rank = detect_role_rank_from_chunk(article_full_str)
            if title_role == "khac" or title_rank == "khac":
                text_role, text_rank = detect_role_rank_from_chunk(article_text)
                chunk_role = title_role if title_role != "khac" else text_role
                chunk_rank = title_rank if title_rank != "khac" else text_rank
            else:
                chunk_role, chunk_rank = title_role, title_rank
            if chunk_role == "khac":
                chunk_role = document_role

            # Split oversized articles into sub-chunks
            sub_texts = _split_article_if_needed(article_text, max_chars)

            for sub_idx, sub_text in enumerate(sub_texts):
                # Continuation sub-chunks carry a synthetic "Điều X. ...\n(tiếp)\n"
                # prefix that does not exist in the source `text`, so locating
                # them via the raw sub_text would return -1. Strip the prefix
                # before probing so spans stay valid for downstream evidence
                # extraction.
                _TIEP_MARKER = "\n(tiếp)\n"
                if _TIEP_MARKER in sub_text:
                    _idx = sub_text.find(_TIEP_MARKER)
                    real_content = sub_text[_idx + len(_TIEP_MARKER):]
                else:
                    real_content = sub_text

                probe = real_content[:50] if len(real_content) >= 50 else real_content
                _span_start = text.find(probe) if probe else -1
                _span_end = _span_start + len(real_content) if _span_start >= 0 else -1

                meta = {
                    "source": path,
                    "order": order,
                    "chunk_index": sub_idx,
                    "article": article_full_str,
                    "article_number": article_num,
                    "article_title": article_title.strip(),
                    "article_full": article_full_str,
                    "text": sub_text,
                    "chunk_type": "article",
                    "role": chunk_role,
                    "span_start": _span_start,
                    "span_end": _span_end,
                }

                if chunk_rank != "khac":
                    meta["rank"] = chunk_rank
                if len(sub_texts) > 1:
                    meta["sub_chunk"] = sub_idx + 1

                chunks.append({"text": sub_text, "meta": meta})

    return chunks


def _split_article_if_needed(
    article_text: str, max_chars: int = DEFAULT_CHUNK_SIZE
) -> List[str]:
    """Split an article into sub-chunks if it exceeds max_chars * 3.

    Splits at section boundaries (khoản numbered items like '1.', '2.') to
    preserve legal structure. Falls back to paragraph-level splitting.

    Args:
        article_text: Full article text
        max_chars: Chunk size target (splits if text > max_chars * 3)

    Returns:
        List of text chunks (1 element if no split needed)
    """
    threshold = max_chars * 3  # 3600 chars default
    if len(article_text) <= threshold:
        return [article_text]

    # Extract header (first line: "Điều X. Title")
    first_nl = article_text.find("\n")
    header = article_text[:first_nl].strip() if first_nl > 0 else ""
    body = article_text[first_nl + 1:].strip() if first_nl > 0 else article_text

    # Split at khoản boundaries: lines starting with "N." or "N)"
    sections = []
    current_section = []
    for line in body.split("\n"):
        stripped = line.strip()
        if re.match(r"^\d+\.\s", stripped) and current_section:
            sections.append("\n".join(current_section))
            current_section = [stripped]
        else:
            current_section.append(stripped)
    if current_section:
        sections.append("\n".join(current_section))

    # Merge sections into chunks ≤ max_chars
    chunks = []
    current_chunk = header
    for section in sections:
        if len(current_chunk) + len(section) + 1 > max_chars and current_chunk != header:
            chunks.append(current_chunk.strip())
            current_chunk = f"{header}\n(tiếp)\n{section}"
        else:
            current_chunk += "\n" + section

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks if chunks else [article_text]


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

    Raises:
        ValueError: When chunk_size <= 0, overlap < 0, or overlap >= chunk_size
            (would cause an infinite loop because the per-iteration step is
            chunk_size - overlap).
    """
    if chunk_size <= 0:
        raise ValueError(f"chunk_size must be positive, got {chunk_size}")
    if overlap < 0:
        raise ValueError(f"overlap must be non-negative, got {overlap}")
    if overlap >= chunk_size:
        raise ValueError(
            f"overlap must be < chunk_size to make forward progress; "
            f"got chunk_size={chunk_size}, overlap={overlap}"
        )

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
