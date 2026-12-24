"""Article + topic dedup (Phase 04 split from core.context)."""

from __future__ import annotations

import re
from pathlib import PurePath, PureWindowsPath
from typing import Dict, List, Optional

from core.context_pkg.intent_filter import _normalize_vi


def _detect_role_rank(text: str):
    """Look up via core.context so unittest.mock.patch on
    `core.context.detect_role_rank_from_chunk` still hits us."""
    from core import context as _ctx
    return _ctx.detect_role_rank_from_chunk(text)


def deduplicate_by_article_topic(
    ctx_items: List[Dict],
    query: Optional[str] = None,
) -> List[Dict]:
    """Deduplicate context items by article number AND by role+rank topic."""
    if len(ctx_items) <= 1:
        return ctx_items

    article_groups: Dict[tuple, List[int]] = {}
    no_article_indices: List[int] = []

    for idx, item in enumerate(ctx_items):
        article_num = _extract_article_number(item)
        if article_num:
            # Sub-chunks of one split article share the article number but carry
            # distinct chunk_index values; include normalized source basename so
            # identical article numbers from different documents never collide.
            s = str(item.get("meta", {}).get("source", ""))
            source_name = (PureWindowsPath(s).name or PurePath(s).name).lower()
            sub_chunk = item.get("meta", {}).get("chunk_index", 0)
            article_groups.setdefault((source_name, article_num, sub_chunk), []).append(idx)
        else:
            no_article_indices.append(idx)

    query_norm = _normalize_vi(query or "")
    prefers_condition_chunk = any(
        term in query_norm
        for term in ("dieu kien", "can co", "yeu cau gi", "tieu chuan")
    )

    def article_candidate_score(index: int) -> float:
        item = ctx_items[index]
        score = float(item.get("rerank_score", 0.0) or 0.0)
        text_norm = _normalize_vi(item.get("text", ""))
        if prefers_condition_chunk and "2. dieu kien can co" in text_norm:
            score += 10.0
        return score

    keep_indices = set(no_article_indices)
    for _art_num, indices in article_groups.items():
        if len(indices) == 1:
            keep_indices.add(indices[0])
        else:
            best_idx = max(indices, key=article_candidate_score)
            keep_indices.add(best_idx)

    after_article_dedup = [ctx_items[i] for i in sorted(keep_indices)]
    return after_article_dedup


def _deduplicate_by_role_rank(ctx_items: List[Dict]) -> List[Dict]:
    """Collapse items sharing the same (role, rank) topic key."""
    if len(ctx_items) <= 1:
        return ctx_items

    topic_groups: Dict[str, List[int]] = {}
    no_topic_indices: List[int] = []

    for idx, item in enumerate(ctx_items):
        tkey = _get_topic_key(item)
        if tkey:
            topic_groups.setdefault(tkey, []).append(idx)
        else:
            no_topic_indices.append(idx)

    keep_indices = set(no_topic_indices)
    for _tkey, indices in topic_groups.items():
        if len(indices) == 1:
            keep_indices.add(indices[0])
        else:
            best_idx = max(
                indices,
                key=lambda i: ctx_items[i].get("rerank_score", 0.0),
            )
            keep_indices.add(best_idx)

    return [ctx_items[i] for i in sorted(keep_indices)]


def _get_topic_key(item: Dict) -> Optional[str]:
    """Extract (role, rank) topic key from chunk metadata or text."""
    meta = item.get("meta", {})
    role = meta.get("role", "")
    rank = meta.get("rank", "")

    if role and rank and rank != "khac" and role != "khac":
        return f"{role}_{rank}"

    text = item.get("text", "")
    if text:
        chunk_role, chunk_rank = _detect_role_rank(text)
        if chunk_role != "khac" and chunk_rank != "khac":
            return f"{chunk_role}_{chunk_rank}"

    return None


def _extract_article_number(item: Dict) -> Optional[str]:
    """Extract article number (e.g., '26') from a context item."""
    meta = item.get("meta", {})
    article = meta.get("article", "") or meta.get("article_full", "")

    match = re.search(r"Điều\s+(\d+)", article)
    if match:
        return match.group(1)

    text = item.get("text", "")
    if text:
        first_line = text.split("\n")[0]
        match = re.search(r"Điều\s+(\d+)", first_line)
        if match:
            return match.group(1)

    return None


__all__ = [
    "deduplicate_by_article_topic",
    "_deduplicate_by_role_rank",
    "_get_topic_key",
    "_extract_article_number",
]
