"""Parent-child article expansion for legal/academic RAG chunks.

When retrieval selects one sub-chunk of a multi-part article (split by
``core.chunking.legal_chunk_article_based`` with ``"\n(tiếp)\n"`` headers),
this expander stitches sibling sub-chunks from the same article back together
within strict character and sibling budgets while deduplicating duplicate hits.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from core.config_helpers import safe_int
from core.text_pkg.basics import _normalize_vi_for_match, tokenize_vi

_CONTINUATION_MARKER = "\n(tiếp)\n"
_BOILERPLATE_PHRASE = "1. yeu cau ve pham chat va nang luc"
_CONCRETE_QUERY_TERMS = (
    "dieu kien", "bang cap", "ngoai ngu", "diem", "nam", "bac",
    "bai bao", "isi", "hoc vien", "bao luu", "thoi hoc", "hoc phi",
)
_SIBLING_CACHE_MAX = 2048
_sibling_token_cache: Dict[Tuple[str, str, int, int, str], Tuple[Set[str], bool]] = {}


def get_parent_child_settings() -> Dict[str, int]:
    """Read parent-child expansion limits from environment variables."""
    return {
        "max_chars": safe_int("PARENT_CHILD_MAX_CHARS", 3000),
        "max_siblings": safe_int("PARENT_CHILD_MAX_SIBLINGS", 4),
    }


def _strip_continuation_header(text: str) -> str:
    """Remove synthetic ``'Điều X. ...\\n(tiếp)\\n'`` header from a continuation chunk."""
    idx = text.find(_CONTINUATION_MARKER)
    if idx == -1:
        return text
    return text[idx + len(_CONTINUATION_MARKER) :].lstrip("\r\n")


def _article_group_key(chunk: Dict) -> Optional[Tuple[str, str]]:
    """Build a stable ``(source, article_id)`` key for grouping sibling sub-chunks."""
    if not isinstance(chunk, dict):
        return None
    meta = chunk.get("meta", {})
    if not isinstance(meta, dict) or meta.get("chunk_type") == "preamble":
        return None
    source = str(meta.get("source", ""))
    article_number = meta.get("article_number")
    if article_number is not None and str(article_number).strip():
        return (source, f"art:{str(article_number).strip().lower()}")
    if "order" in meta and meta.get("chunk_type") == "article":
        return (source, f"ord:{meta['order']}")
    return None


def _safe_chunk_index(chunk: Dict, fallback: int = 0) -> int:
    meta = chunk.get("meta", {})
    if not isinstance(meta, dict):
        return fallback
    raw = meta.get("chunk_index", fallback)
    try:
        return int(raw) if raw is not None else fallback
    except (TypeError, ValueError):
        return fallback


def _copy_item(item: Dict) -> Dict:
    copied = dict(item)
    meta = item.get("meta")
    copied["meta"] = dict(meta) if isinstance(meta, dict) else {}
    return copied


def _find_matched_pos(item: Dict, siblings: List[Dict]) -> int:
    meta = item.get("meta", {})
    if isinstance(meta, dict) and "chunk_index" in meta and meta["chunk_index"] is not None:
        try:
            target_idx = int(meta["chunk_index"])
        except (TypeError, ValueError):
            target_idx = None
        if target_idx is not None:
            for pos, sib in enumerate(siblings):
                if _safe_chunk_index(sib, fallback=-1) == target_idx:
                    return pos

    item_text = str(item.get("text", "") or "")
    if item_text:
        for pos, sib in enumerate(siblings):
            if str(sib.get("text", "") or "") == item_text:
                return pos
        prefix = _strip_continuation_header(item_text)[:80].strip()
        if prefix:
            for pos, sib in enumerate(siblings):
                sib_clean = _strip_continuation_header(str(sib.get("text", "") or "")).strip()
                if sib_clean.startswith(prefix) or prefix in sib_clean:
                    return pos
    return 0


def _tokenize_fast(text: str) -> Set[str]:
    toks: Set[str] = set()
    for tok in tokenize_vi(text):
        if len(tok) >= 2:
            toks.add(tok)
            folded = _normalize_vi_for_match(tok)
            if len(folded) >= 2:
                toks.add(folded)
    return toks


def _sibling_features(
    key: Optional[Tuple[str, str]],
    sib: Dict,
    pos: int,
) -> Tuple[Set[str], bool]:
    raw = str(sib.get("text", "") or "")
    cidx = _safe_chunk_index(sib, fallback=pos)
    cache_key = (key[0] if key else "", key[1] if key else "", cidx, len(raw), raw[:32])
    cached = _sibling_token_cache.get(cache_key)
    if cached is not None:
        return cached
    body = _strip_continuation_header(raw) if cidx > 0 else raw
    tokens = _tokenize_fast(body)
    norm_text = _normalize_vi_for_match(body)
    is_boilerplate = _BOILERPLATE_PHRASE in norm_text
    entry = (tokens, is_boilerplate)
    if len(_sibling_token_cache) >= _SIBLING_CACHE_MAX:
        _sibling_token_cache.pop(next(iter(_sibling_token_cache)))
    _sibling_token_cache[cache_key] = entry
    return entry


def _query_token_pairs(query: str) -> Tuple[List[Tuple[str, str]], bool]:
    pairs: List[Tuple[str, str]] = []
    seen: Set[str] = set()
    for tok in tokenize_vi(query):
        if len(tok) >= 2 and tok not in seen:
            seen.add(tok)
            pairs.append((tok, _normalize_vi_for_match(tok)))
    norm_q = _normalize_vi_for_match(query)
    asks_concrete = any(term in norm_q for term in _CONCRETE_QUERY_TERMS)
    return pairs, asks_concrete


def _candidate_positions(matched_pos: int, total: int) -> List[int]:
    order: List[int] = [matched_pos]
    seen: Set[int] = {matched_pos}
    if matched_pos != 0:
        order.append(0)
        seen.add(0)
    for dist in range(1, total):
        for idx in (matched_pos + dist, matched_pos - dist):
            if 0 <= idx < total and idx not in seen:
                order.append(idx)
                seen.add(idx)
    return order


def _rank_candidates_for_query(
    key: Optional[Tuple[str, str]],
    siblings: List[Dict],
    matched_pos: int,
    q_pairs: List[Tuple[str, str]],
    asks_concrete: bool,
) -> List[int]:
    base_order = _candidate_positions(matched_pos, len(siblings))
    if not q_pairs:
        return base_order
    others = base_order[1:]
    tie_rank = {pos: idx for idx, pos in enumerate(others)}
    scored: List[Tuple[float, int, int]] = []
    for pos in others:
        sib_tokens, is_boilerplate = _sibling_features(key, siblings[pos], pos)
        overlap = sum(
            1 for tok, folded in q_pairs if tok in sib_tokens or folded in sib_tokens
        )
        penalized = is_boilerplate and asks_concrete
        score = float(overlap) - (3.0 if penalized else 0.0)
        if _safe_chunk_index(siblings[pos], fallback=pos) == 0 and not penalized:
            score += 0.5
        scored.append((-score, tie_rank[pos], pos))
    scored.sort()
    return [matched_pos] + [pos for _, _, pos in scored]


def _stitch_siblings(siblings: List[Dict], chosen_positions: List[int]) -> str:
    parts: List[str] = []
    for i, pos in enumerate(sorted(chosen_positions)):
        raw = str(siblings[pos].get("text", "") or "")
        part = raw if i == 0 else _strip_continuation_header(raw)
        if part:
            parts.append(part)
    return "\n".join(parts)


def expand_to_parent_articles(
    selected_items: List[Dict],
    all_chunks: List[Dict],
    *,
    max_passage_chars: int = 2400,
    max_total_chars: int = 6000,
    max_siblings_per_article: Optional[int] = None,
    query: str = "",
) -> List[Dict]:
    """Expand retrieved sub-chunks with sibling chunks from the same article.

    Never mutates ``selected_items``, ``all_chunks``, or nested ``meta`` dicts.
    Deduplicates multiple selected sub-chunks belonging to the same article,
    preserving the highest-ranked hit's scores and metadata.
    """
    if not selected_items:
        return []
    if not all_chunks:
        return [_copy_item(item) for item in selected_items]

    groups: Dict[Tuple[str, str], List[Dict]] = {}
    for chunk in all_chunks:
        key = _article_group_key(chunk)
        if key is not None:
            groups.setdefault(key, []).append(chunk)
    for group in groups.values():
        group.sort(key=_safe_chunk_index)

    q_pairs, asks_concrete = _query_token_pairs(query) if query else ([], False)

    settings = get_parent_child_settings()
    effective_passage_cap = min(max_passage_chars, settings["max_chars"])
    effective_max_sibs = max(
        1,
        max_siblings_per_article
        if max_siblings_per_article is not None
        else settings["max_siblings"],
    )

    expanded_keys: Set[Tuple[str, str]] = set()
    used_chars = 0
    results: List[Dict] = []

    for idx, item in enumerate(selected_items):
        copied = _copy_item(item)
        item_text = str(copied.get("text", "") or "")
        key = _article_group_key(copied)
        # Keep room for the next passage, so widening the best article never leaves
        # the LLM with a single source.
        following = selected_items[idx + 1 : idx + 2]
        reserved = sum(len(str(it.get("text", "") or "")) for it in following)

        if key is not None and key in expanded_keys:
            continue

        siblings = groups.get(key, []) if key is not None else []
        if len(siblings) <= 1:
            results.append(copied)
            used_chars += len(item_text)
            if key is not None:
                expanded_keys.add(key)
            continue

        matched_pos = _find_matched_pos(copied, siblings)
        item_budget = max(
            len(item_text),
            min(effective_passage_cap, max(0, max_total_chars - used_chars - reserved)),
        )
        candidates = (
            _rank_candidates_for_query(key, siblings, matched_pos, q_pairs, asks_concrete)
            if q_pairs
            else _candidate_positions(matched_pos, len(siblings))
        )

        chosen: List[int] = [matched_pos]
        for cand in candidates[1:]:
            if len(chosen) >= effective_max_sibs:
                break
            trial = chosen + [cand]
            if len(_stitch_siblings(siblings, trial)) <= item_budget:
                chosen.append(cand)

        chosen.sort()
        stitched = _stitch_siblings(siblings, chosen) if len(chosen) > 1 else item_text
        copied["text"] = stitched
        copied["meta"]["parent_expanded"] = len(chosen) > 1
        copied["meta"]["expanded_chunk_indices"] = [
            _safe_chunk_index(siblings[pos], fallback=pos) for pos in chosen
        ]

        results.append(copied)
        used_chars += len(stitched)
        if key is not None:
            expanded_keys.add(key)

    return results


__all__ = ["expand_to_parent_articles", "get_parent_child_settings"]
