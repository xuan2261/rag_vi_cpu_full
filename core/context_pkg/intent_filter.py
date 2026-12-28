"""Query-intent context filter (Phase 04 split from core.context).

Removes context items whose detected role/rank disagrees with the
query's role/rank — prevents the LLM from quoting "giáo viên" passages
when the user asks about "giảng viên" (and vice versa).
"""

from __future__ import annotations

import unicodedata
from typing import Dict, List, Tuple

from utils.legal_utils import detect_role_rank_from_chunk, rank_from_title


def _normalize_vi(text: str) -> str:
    """Strip Vietnamese diacritics/tones for fuzzy matching.

    'giàng viên' -> 'giang vien', 'giảng viên' -> 'giang vien'
    """
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn").lower()


def filter_context_by_query_intent(
    query: str, ctx_items: List[Dict]
) -> Tuple[List[Dict], List[str]]:
    """Filter context items BEFORE LLM based on query intent.

    Returns:
        (filtered_ctx_items, warnings)
    """
    warnings: List[str] = []
    query_lower = query.lower()
    query_ascii = _normalize_vi(query)

    from utils.legal_utils import detect_role_and_rank_from_query
    expected_role, expected_rank = detect_role_and_rank_from_query(query)
    query_says_giang_vien = "giảng viên" in query_lower or "giang vien" in query_ascii
    query_says_giao_vien = "giáo viên" in query_lower or "giao vien" in query_ascii

    if expected_role is None and expected_rank is None:
        return ctx_items, []

    filtered_items: List[Dict] = []
    removed_items: List[Dict] = []

    for item in ctx_items:
        text = item.get("text", "")
        meta = item.get("meta", {})

        meta_article_title = meta.get("article_title", "").lower()
        article_full = meta.get("article_full", "").lower()
        text_first_line = text.split("\n")[0].lower() if text else ""

        if meta_article_title and meta_article_title != "unknown":
            article_title = meta_article_title
        elif article_full:
            article_title = article_full
        else:
            article_title = text_first_line

        # Only the title says which job an article is about. Bodies mention other
        # ranks ("đang giữ ngạch Bác sĩ chính") and used to drop the right article.
        chunk_role, chunk_rank = detect_role_rank_from_chunk(article_title)
        generic_rank = rank_from_title(article_title)
        if generic_rank != "khac":
            chunk_rank = generic_rank

        matches = True
        reason = ""

        if expected_rank is not None and chunk_rank != "khac":
            if chunk_rank != expected_rank:
                matches = False
                reason = f"rank mismatch: expected {expected_rank}, got {chunk_rank}"

        if expected_role is not None and chunk_role != "khac":
            if chunk_role != expected_role:
                matches = False
                reason = f"role mismatch: expected {expected_role}, got {chunk_role}"

        if matches and expected_role == "giang_vien":
            title_has_giang_vien = "giảng viên" in article_title
            title_has_giao_vien = "giáo viên" in article_title
            if query_says_giang_vien and not query_says_giao_vien:
                if title_has_giao_vien and not title_has_giang_vien:
                    matches = False
                    reason = "title contains 'giáo viên' but query asks 'giảng viên'"
            elif query_says_giao_vien and not query_says_giang_vien:
                if title_has_giang_vien and not title_has_giao_vien:
                    matches = False
                    reason = "title contains 'giảng viên' but query asks 'giáo viên'"

        if matches:
            filtered_items.append(item)
        else:
            removed_items.append({
                "source": meta.get("source", "unknown"),
                "article_title": article_title,
                "reason": reason,
            })

    if removed_items:
        warnings.append(
            f"Đã lọc bỏ {len(removed_items)}/{len(ctx_items)} nguồn không liên quan"
        )

    if len(filtered_items) == 0 and len(ctx_items) > 0:
        filtered_items = ctx_items[:3]
        warnings.append(
            "Không tìm thấy nguồn phù hợp chính xác, sử dụng kết quả gần nhất"
        )

    return filtered_items, warnings


__all__ = [
    "_normalize_vi",
    "filter_context_by_query_intent",
]
