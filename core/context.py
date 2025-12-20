"""
=============================================================================
                    CORE CONTEXT PROCESSING MODULE
                    RAG Vietnamese System - Học viện Hải quân
=============================================================================

Context filtering and validation functions for RAG pipeline.
Ensures LLM receives only relevant context based on query intent.
"""

import re
from typing import Dict, List, Optional, Tuple

from utils.legal_utils import detect_role_rank_from_chunk


def filter_context_by_query_intent(
    query: str, ctx_items: List[Dict]
) -> Tuple[List[Dict], List[str]]:
    """
    Filter context items BEFORE sending to LLM based on query intent.
    This prevents LLM from seeing irrelevant sources.

    Args:
        query: User's question
        ctx_items: List of context items with text and metadata

    Returns:
        (filtered_ctx_items, warnings)
    """
    warnings = []
    query_lower = query.lower()

    # Detect expected role and rank
    expected_role = None
    expected_rank = None

    # Role detection
    if "giảng viên" in query_lower or "giang vien" in query_lower:
        expected_role = "giang_vien"
    elif "nghiên cứu viên" in query_lower:
        expected_role = "nghien_cuu"
    elif "kỹ sư" in query_lower:
        expected_role = "ky_su"

    # Rank detection - IMPORTANT: Check "cao cấp" before "chính"
    if "cao cấp" in query_lower:
        expected_rank = "cao_cap"
    elif "chính" in query_lower and "cao cấp" not in query_lower:
        expected_rank = "chinh"

    # If no specific role/rank detected, return all items
    if expected_role is None and expected_rank is None:
        return ctx_items, []

    filtered_items = []
    removed_items = []

    for item in ctx_items:
        text = item.get("text", "")
        meta = item.get("meta", {})

        # Get article title from metadata with fallback chain
        meta_article_title = meta.get("article_title", "").lower()
        article_full = meta.get("article_full", "").lower()
        text_first_line = text.split("\n")[0].lower() if text else ""

        # Use best available title source
        if meta_article_title and meta_article_title != "unknown":
            article_title = meta_article_title
        elif article_full:
            article_title = article_full
        else:
            article_title = text_first_line

        # Detect role and rank from chunk
        chunk_role, chunk_rank = detect_role_rank_from_chunk(text)

        # Also check article title for more accuracy
        title_role, title_rank = detect_role_rank_from_chunk(article_title)

        # Use the more specific detection
        if title_rank != "khac":
            chunk_rank = title_rank
        if title_role != "khac":
            chunk_role = title_role

        # Check if item matches expected criteria
        matches = True
        reason = ""

        # Check rank match (most important for disambiguation)
        if expected_rank is not None and chunk_rank != "khac":
            if chunk_rank != expected_rank:
                matches = False
                reason = f"rank mismatch: expected {expected_rank}, got {chunk_rank}"

        # Check role match
        if expected_role is not None and chunk_role != "khac":
            if chunk_role != expected_role:
                matches = False
                reason = f"role mismatch: expected {expected_role}, got {chunk_role}"

        if matches:
            filtered_items.append(item)
        else:
            removed_items.append(
                {
                    "source": meta.get("source", "unknown"),
                    "article_title": article_title,
                    "reason": reason,
                }
            )

    # Generate warnings
    if removed_items:
        warnings.append(
            f"Đã lọc bỏ {len(removed_items)}/{len(ctx_items)} nguồn không liên quan"
        )

    # Ensure we always return at least some results
    if len(filtered_items) == 0 and len(ctx_items) > 0:
        # Return top items if all filtered out
        filtered_items = ctx_items[:3]
        warnings.append(
            "Không tìm thấy nguồn phù hợp chính xác, sử dụng kết quả gần nhất"
        )

    return filtered_items, warnings


def validate_citations_against_query(
    answer: str, citations: List[str], query: str, ctx_items: List[Dict]
) -> Tuple[str, List[str]]:
    """
    Validate that citations in answer match the provided context.
    Fix any invalid citation references.

    Args:
        answer: LLM response with citations
        citations: List of citation strings
        query: Original query
        ctx_items: Context items used

    Returns:
        (validated_answer, warnings)
    """
    warnings = []

    # Find all citation references in answer
    citation_refs = re.findall(r"\[(\d+)\]", answer)

    if not citation_refs:
        return answer, warnings

    max_valid_citation = len(citations)
    invalid_refs = []

    for ref in citation_refs:
        ref_num = int(ref)
        if ref_num < 1 or ref_num > max_valid_citation:
            invalid_refs.append(ref_num)

    if invalid_refs:
        warnings.append(
            f"Phát hiện {len(invalid_refs)} citation không hợp lệ: {invalid_refs}"
        )

        # Replace invalid citations with valid ones or remove them
        validated_answer = answer
        for invalid_ref in set(invalid_refs):
            # Replace with closest valid citation or remove
            if max_valid_citation > 0:
                # Use last valid citation as replacement
                validated_answer = validated_answer.replace(
                    f"[{invalid_ref}]", f"[{max_valid_citation}]"
                )
            else:
                # Remove citation entirely
                validated_answer = validated_answer.replace(f"[{invalid_ref}]", "")

        return validated_answer, warnings

    return answer, warnings


def reorder_context_by_relevance(ctx_items: List[Dict], query: str) -> List[Dict]:
    """
    Reorder context items to put most relevant first.
    Uses Lost in the Middle strategy - important items at start and end.

    Args:
        ctx_items: List of context items
        query: User query

    Returns:
        Reordered context items
    """
    if len(ctx_items) <= 2:
        return ctx_items

    # Split into chunks for reordering
    n = len(ctx_items)

    # Put best items at start and end (Lost in the Middle)
    reordered = []

    # First half of high-scoring items
    reordered.extend(ctx_items[: n // 3])

    # Middle (lower priority items)
    reordered.extend(ctx_items[2 * n // 3 :])

    # Last third (also important due to recency bias)
    reordered.extend(ctx_items[n // 3 : 2 * n // 3])

    return reordered


def format_context_for_llm(ctx_items: List[Dict], max_tokens: int = 2000) -> str:
    """
    Format context items for LLM consumption.

    Args:
        ctx_items: List of context items
        max_tokens: Approximate token limit

    Returns:
        Formatted context string
    """
    result = []
    estimated_tokens = 0

    for i, item in enumerate(ctx_items, 1):
        text = item.get("text", "")
        meta = item.get("meta", {})

        # Get source info
        source = meta.get("source", "")
        article_title = meta.get("article_title", "")
        article_full = meta.get("article_full", "")

        # Use best available title
        title = (
            article_full or article_title or source.split("/")[-1]
            if source
            else f"Nguồn {i}"
        )

        # Format context entry
        entry = f"[{i}] {title}\n{text}\n"

        # Estimate tokens (rough: 1 token ≈ 4 chars for Vietnamese)
        entry_tokens = len(entry) // 4

        if estimated_tokens + entry_tokens > max_tokens:
            break

        result.append(entry)
        estimated_tokens += entry_tokens

    return "\n---\n".join(result)
