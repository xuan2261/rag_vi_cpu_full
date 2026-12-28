"""
Search và retrieval utilities cho hệ thống RAG tiếng Việt
"""

import re
import unicodedata
from typing import Any, Callable, Dict, List, Optional, Tuple

from .config_values import get_config
from .context import compress_passage
from .subsection_rules import apply_keep_rule, should_skip
from .text_processing import estimate_tokens, nice_title


# Institution type detection patterns for context labeling
_INSTITUTION_PATTERNS = [
    ("Học viện Quốc phòng", "HVQP"),
    ("học viện quốc phòng", "HVQP"),
    ("trường sĩ quan, trường đại học", "Trường SQ/ĐH"),
    ("trường sĩ quan", "Trường SQ/ĐH"),
    ("trường đại học", "Trường SQ/ĐH"),
    ("học viện chuyên ngành", "HV chuyên ngành"),
    ("trường cao đẳng", "Trường CĐ"),
    ("trường trung cấp", "Trường TC"),
    ("trường quân sự quân khu", "Trường QS QK"),
]


def _extract_institution_label(item: Dict) -> str:
    """Extract institution type label from context item metadata.

    Checks article_title and text first line for institution patterns.
    Returns short label like 'HVQP', 'Trường SQ/ĐH', 'Trường CĐ', etc.
    """
    meta = item.get("meta", {})
    article_title = meta.get("article_title", "").lower()
    text = item.get("text", "")
    first_line = text.split("\n")[0].lower() if text else ""

    # Check both article_title and first line of text
    for source in (article_title, first_line):
        for pattern, label in _INSTITUTION_PATTERNS:
            if pattern in source:
                return label
    return ""


def _strip_pham_chat_section(text: str) -> str:
    """Strip '1. Yêu cầu về phẩm chất và năng lực' section from passage.

    When user asks about 'điều kiện', the phẩm chất narrative wastes token
    budget. This strips it, keeping only the conditions section.
    """
    import re
    # Find "2. Điều kiện cần có" marker
    m = re.search(r'\n\s*2\.\s*Điều kiện cần có', text)
    if m:
        # Keep article header (first line) + conditions section
        first_nl = text.find('\n')
        header = text[:first_nl + 1] if first_nl > 0 else ""
        return header.strip() + "\n" + text[m.start():].strip()
    return text


def _normalize_query_for_match(text: str) -> str:
    """Lowercase and strip Vietnamese marks for intent keywords."""
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn").lower()


def _keep_numbered_section(text: str, section_pattern: str) -> str:
    """Keep article header plus one numbered section matching section_pattern."""
    match = re.search(section_pattern, text, flags=re.IGNORECASE)
    if not match:
        return text

    section_start = match.start()
    if text[section_start:section_start + 1] == "\n":
        section_start += 1

    section_text = text[section_start:]
    next_match = re.search(r"\n\s*\d+\.\s+", section_text[1:])
    if next_match:
        section_text = section_text[: next_match.start() + 1]

    first_nl = text.find("\n")
    header = text[:first_nl].strip() if first_nl > 0 else ""
    if header and section_start > first_nl:
        return f"{header}\n{section_text.strip()}"
    return section_text.strip()


def _keep_lettered_item_in_numbered_section(
    text: str,
    section_pattern: str,
    letter: str,
) -> str:
    """Keep article header, section heading, and one lettered item."""
    section = _keep_numbered_section(text, section_pattern)
    if section == text:
        return text

    letter_match = re.search(
        rf"(?:^|\n)\s*{re.escape(letter)}\)\s+",
        section,
        flags=re.IGNORECASE,
    )
    if not letter_match:
        return section

    next_letter = re.search(
        r"\n\s*[a-zđ]\)\s+",
        section[letter_match.end():],
        flags=re.IGNORECASE,
    )
    item_end = (
        letter_match.end() + next_letter.start()
        if next_letter
        else len(section)
    )
    section_prefix = section[: letter_match.start()].strip()
    item_text = section[letter_match.start(): item_end].strip()
    return f"{section_prefix}\n{item_text}".strip()


def _compact_condition_subsections(text: str, max_chars: int) -> str:
    """Preserve a/b/c/d condition headings within tight Qwen3 context budgets."""
    marker = re.search(r"(?:^|\n)\s*2\.\s*Điều kiện cần có\b", text, flags=re.IGNORECASE)
    if not marker or len(text) <= max_chars:
        return text

    first_nl = text.find("\n")
    header = text[:first_nl].strip() if first_nl > 0 else ""
    condition_text = text[marker.start():].strip()
    section_matches = list(
        re.finditer(r"(?m)^\s*([a-dđ])\)\s+.*$", condition_text, flags=re.IGNORECASE)
    )
    if not section_matches:
        return text

    header_budget = len(header) + 32
    per_section = max(220, min(520, (max_chars - header_budget) // max(1, len(section_matches))))
    compact_parts = []
    for idx, match in enumerate(section_matches):
        start = match.start()
        end = section_matches[idx + 1].start() if idx + 1 < len(section_matches) else len(condition_text)
        section = condition_text[start:end].strip()
        if len(section) > per_section:
            truncated = section[:per_section]
            breakpoints = [
                truncated.rfind("\n"),
                truncated.rfind(";"),
                truncated.rfind("."),
            ]
            cut = max(breakpoints)
            if cut > per_section * 0.45:
                truncated = truncated[: cut + 1]
            section = truncated.rstrip(" ,;")
        compact_parts.append(section)

    prefix = f"{header}\n2. Điều kiện cần có" if header else "2. Điều kiện cần có"
    return prefix + "\n" + "\n".join(compact_parts)


def _select_relevant_subsection(text: str, query: str) -> str:
    """Narrow mixed legal articles to the subsection requested by the query."""
    if not query or not text:
        return text

    if _subsection_rules_enabled():
        config = get_config()
        selected = apply_keep_rule(
            text,
            query,
            getattr(config, "SUBSECTION_RULES_PATH"),
            _keep_numbered_section,
            _keep_lettered_item_in_numbered_section,
        )
        if selected is not None:
            return selected

    q = _normalize_query_for_match(query)
    asks_cntt = any(term in q for term in ("cong nghe thong tin", "cntt", "tin hoc"))
    asks_foreign = "ngoai ngu" in q
    asks_task = "nhiem vu" in q
    asks_giang_vien = "giang vien" in q and "hoc vien" not in q
    asks_hoc_vien = "hoc vien" in q
    asks_truong_khoa = "truong khoa" in q
    asks_retake = "thi lai" in q
    asks_exam_eligibility = (
        "khong du dieu kien" in q
        and "du thi ket thuc hoc phan" in q
    )

    if asks_cntt and not asks_foreign:
        return _keep_numbered_section(
            text,
            r"(?:^|\n)\s*2\.\s*Các trường hợp được miễn điều kiện về công nghệ thông tin\b",
        )

    if asks_foreign and not asks_cntt:
        return _keep_numbered_section(
            text,
            r"(?:^|\n)\s*1\.\s*Các trường hợp được miễn điều kiện về ngoại ngữ\b",
        )

    if asks_task and asks_giang_vien:
        return _keep_numbered_section(text, r"(?:^|\n)\s*1\.\s*Giảng viên\b")

    if asks_task and asks_hoc_vien:
        return _keep_numbered_section(text, r"(?:^|\n)\s*2\.\s*Học viên\b")

    if asks_truong_khoa:
        return _keep_numbered_section(text, r"(?:^|\n)\s*\d+\.\s*Các khoa giảng viên\b")

    if asks_retake:
        return _keep_numbered_section(
            text,
            r"(?:^|\n)\s*2\.\s*Sau khi học xong mỗi học phần\b",
        )

    if asks_exam_eligibility:
        return _keep_lettered_item_in_numbered_section(
            text,
            r"(?:^|\n)\s*3\.\s*Điều kiện dự thi kết thúc học phần\b",
            "a",
        )

    return text


def _should_skip_for_query(text: str, query: str) -> bool:
    """Drop clearly unrelated passages for exact high-noise query classes."""
    if not query or not text:
        return False

    if _subsection_rules_enabled():
        config = get_config()
        skip = should_skip(text, query, getattr(config, "SUBSECTION_RULES_PATH"))
        if skip is True:
            return True

    q = _normalize_query_for_match(query)
    body = _normalize_query_for_match(text)
    asks_cntt = any(term in q for term in ("cong nghe thong tin", "cntt", "tin hoc"))
    asks_foreign = "ngoai ngu" in q
    asks_exemption = (
        ("mien" in q and "dieu kien" in q)
        or (
            "khong can" in q
            and "dieu kien" in q
            and (asks_cntt or asks_foreign)
        )
    )

    asks_giang_vien = "giang vien" in q and "giao vien" not in q
    if asks_giang_vien and "giao vien" in body and "giang vien" not in body:
        return True

    if asks_exemption and asks_cntt and not asks_foreign:
        return "mien dieu kien ve cong nghe thong tin" not in body
    if asks_exemption and asks_foreign and not asks_cntt:
        return "mien dieu kien ve ngoai ngu" not in body

    asks_retake = "thi lai" in q
    asks_voluntary_study = any(
        term in q
        for term in ("tu nguyen", "hoc bu", "hoc tang cuong", "le phi", "tien", "dong phi", "nop")
    )
    if asks_retake and not asks_voluntary_study:
        if not any(
            term in body for term in (
                "sau khi hoc xong moi hoc phan",
                "du thi hai lan",
                "lan thu hai la thi lai",
                "diem thi lai duoi 5,0",
            )
        ):
            return True
        noisy_voluntary = any(
            term in body for term in (
                "hoc bu",
                "hoc tang cuong",
                "dang ki tu nguyen",
                "nop le phi",
                "lay thu bu chi",
            )
        )
        if noisy_voluntary:
            return True

    asks_exam_eligibility = (
        "khong du dieu kien" in q
        and "du thi ket thuc hoc phan" in q
    )
    if asks_exam_eligibility:
        if not (
            "tham gia hoc tap tren lop tu 80%" in body
            and "du so lan kiem tra" in body
            and "diem trung binh danh gia qua trinh" in body
        ):
            return True
        unrelated_exam_policy = any(
            term in body for term in (
                "xu li vi pham",
                "thi tot nghiep",
                "khoa luan tot nghiep",
            )
        )
        has_course_exam_condition = "du thi ket thuc hoc phan" in body
        if unrelated_exam_policy and not has_course_exam_condition:
            return True

    asks_truong_khoa = "truong khoa" in q and "nhiem vu" in q
    if asks_truong_khoa and "cac khoa giang vien" not in body:
        return True
    return False


def _subsection_rules_enabled() -> bool:
    return bool(getattr(get_config(), "SUBSECTION_RULES_ENABLED", False))


def format_context_with_token_limit(
    items: List[Dict], max_tokens: int = None, logger=None,
    max_passages: int = None, query: str = None,
    kept_items_out: Optional[List[Dict]] = None,
) -> str:
    """
    Format context with token limit to prevent context window overflow.
    Compresses individual passages to MAX_PASSAGE_CHARS before formatting
    to remove boilerplate and keep context concise for LLM.

    Args:
        items: List of context items with 'meta' and 'text' fields
        max_tokens: Maximum number of tokens allowed (uses config if None)
        logger: Optional logger for debugging
        max_passages: Maximum passages to include (applied before formatting)
        query: Original user query for intent-aware compression
        kept_items_out: Optional list populated with kept original items aligned to [1..N]

    Returns:
        Formatted context string
    """
    config = get_config()
    if max_tokens is None:
        max_tokens = getattr(config, "MAX_CONTEXT_TOKENS", 2048)
    max_passage_chars = getattr(config, "MAX_PASSAGE_CHARS", 800)

    # Detect if query asks about conditions — strip phẩm chất if so
    query_asks_conditions = False
    if query:
        q_lower = query.lower()
        query_asks_conditions = any(
            kw in q_lower for kw in ("điều kiện", "cần có", "yêu cầu gì", "tiêu chuẩn")
        )

    # Apply passage cap BEFORE formatting
    if max_passages is not None and len(items) > max_passages:
        if logger:
            logger.step_debugging(
                f"Passage cap applied: {len(items)} → {max_passages} passages"
            )
        items = items[:max_passages]

    # Keyword rules may only remove supporting passages: the best-scored hit always
    # stays, and a rule that would empty the context is ignored.
    skipped = {n for n, it in enumerate(items) if _should_skip_for_query(it["text"], query)}
    ranked = [float(it.get("rerank_score") or it.get("rrf_score") or 0.0) for it in items]
    if ranked and max(ranked) > 0:
        skipped.discard(ranked.index(max(ranked)))
    if len(skipped) == len(items):
        skipped = set()

    # Passages are kept whole, best first, until the budget is used. Splitting the
    # budget evenly cut the answer out of long articles that had just been
    # expanded, while short passages left their share unused.

    lines = []
    total_tokens = 0
    display_idx = 0

    for i, it in enumerate(items, 1):
        art = it["meta"].get("article", "") or it["meta"].get("article_full", "")
        src = it["meta"]["source"]
        title = nice_title(src)

        # Query-aware pre-strip: remove phẩm chất section when asking about conditions
        raw_text = it["text"]
        if i - 1 in skipped:
            if logger:
                logger.step_debugging(
                    f"Skipped unrelated exemption passage at item {i}"
                )
            continue
        display_idx += 1
        if query_asks_conditions:
            raw_text = _strip_pham_chat_section(raw_text)
        raw_text = _select_relevant_subsection(raw_text, query)
        if query_asks_conditions:
            raw_text = _compact_condition_subsections(raw_text, max_passage_chars)

        # Compress passage to remove boilerplate before formatting
        passage_text = compress_passage(raw_text, max_passage_chars)

        # Add institution label for disambiguation between school types
        institution = _extract_institution_label(it)
        # Use PROMINENT label that small LLMs can't miss
        if institution:
            label_line = f"=== {institution.upper()} ===\n"
        else:
            label_line = ""

        # Format this item
        item_text = f"[{display_idx}] {art} {title}\n{label_line}{passage_text}\n"
        item_tokens = estimate_tokens(item_text)

        # Check if adding this item would exceed token limit
        if total_tokens + item_tokens > max_tokens:
            # Always keep >=1 passage: if nothing has been added yet, truncate
            # this first passage to fit so the LLM never receives empty context.
            if not lines:
                header = f"[{display_idx}] {art} {title}\n{label_line}"
                budget_chars = max(1, max_tokens * 3 - len(header) - 1)
                truncated = passage_text[:budget_chars].rstrip()
                item_text = f"{header}{truncated}\n"
                lines.append(item_text)
                if kept_items_out is not None:
                    kept_items_out.append(it)
                total_tokens += estimate_tokens(item_text)
            else:
                # Use what is left for the start of this passage if it is worth it.
                header = f"[{display_idx}] {art} {title}\n{label_line}"
                budget_chars = (max_tokens - total_tokens) * 3 - len(header) - 1
                if budget_chars >= 300:
                    cut = passage_text[:budget_chars]
                    cut = cut[: max(cut.rfind("\n"), cut.rfind(". ") + 1, int(budget_chars * 0.6))]
                    lines.append(f"{header}{cut.rstrip()}\n")
                    if kept_items_out is not None:
                        kept_items_out.append(it)
                    total_tokens += estimate_tokens(lines[-1])
            if logger:
                logger.step_debugging(
                    f"Context truncated at item {display_idx - 1} to stay within {max_tokens} token limit"
                )
            break

        lines.append(item_text)
        if kept_items_out is not None:
            kept_items_out.append(it)
        total_tokens += item_tokens

    context = "\n".join(lines)
    if logger:
        logger.step_debugging(
            f"Context formatted: {len(lines)} items, ~{total_tokens} tokens, {len(context)} chars"
        )
    return context


def format_context(items: List[Dict], logger=None) -> str:
    """Legacy format_context function - now uses token-aware version"""
    return format_context_with_token_limit(items, logger=logger)


def reorder_context(items: List[Dict], logger=None) -> List[Dict]:
    """
    Sort context items by rerank_score descending.
    Simple descending order works better with small LLMs (1-3B) that have
    limited attention span — most relevant passage first ensures it gets used.

    Args:
        items: List of context items with optional 'rerank_score' field
        logger: Optional logger for debugging

    Returns:
        Sorted list of context items (highest score first)
    """
    if not items or "rerank_score" not in items[0]:
        return items

    sorted_items = sorted(items, key=lambda x: x.get("rerank_score", 0), reverse=True)

    if logger:
        logger.step_debugging("Context sorted by rerank_score descending")
    return sorted_items


def normalize_scores(d: Dict[int, float]) -> Dict[int, float]:
    """
    Min-max normalization with division by zero protection.
    """
    if not d:
        return {}
    vals = list(d.values())
    if not vals:
        return {}
    mn, mx = min(vals), max(vals)
    if mx - mn < 1e-9:
        return {k: 1.0 for k in d}
    return {k: (v - mn) / (mx - mn) for k, v in d.items()}


def calculate_hybrid_score(
    faiss_scores: Dict[int, float],
    bm25_scores: Dict[int, float],
    alpha: float = 0.85,
    bm25_boost: float = 1.0,
) -> Dict[int, float]:
    """
    Tính điểm hybrid từ FAISS và BM25 scores

    Args:
        faiss_scores: Dict mapping chunk_id -> faiss score (normalized)
        bm25_scores: Dict mapping chunk_id -> bm25 score (normalized)
        alpha: Weight for FAISS scores (1-alpha for BM25)
        bm25_boost: Boost factor for BM25 scores

    Returns:
        Dict mapping chunk_id -> hybrid score
    """


    fa = normalize_scores(faiss_scores)
    bm = normalize_scores(bm25_scores)
    ids = set(list(fa.keys()) + list(bm.keys()))

    scores = {
        cid: alpha * fa.get(cid, 0.0) + (1 - alpha) * bm25_boost * bm.get(cid, 0.0)
        for cid in ids
    }

    return scores


def apply_role_rank_boost(
    scores: Dict[int, float],
    chunks: List[Dict],
    expected_role: str | None,
    expected_rank: str | None,
    logger=None,
) -> Dict[int, float]:
    """
    Apply score adjustment based on role-rank matching

    Args:
        scores: Dict mapping chunk_id -> score
        chunks: List of all chunks with metadata
        expected_role: Expected role from query (e.g., 'giang_vien')
        expected_rank: Expected rank from query (e.g., 'chinh', 'cao_cap')
        logger: Optional logger for debugging

    Returns:
        Dict mapping chunk_id -> adjusted score
    """
    if not expected_role and not expected_rank:
        return scores

    adjusted_scores = {}
    for cid, score in scores.items():
        if cid < len(chunks):
            chunk_meta = chunks[cid]["meta"]
            chunk_role = chunk_meta.get("role", "khac")
            chunk_rank = chunk_meta.get("rank")

            # Score adjustment multipliers
            score_multiplier = 1.0

            # Both role and rank specified
            if expected_role and expected_rank:
                if chunk_role == expected_role and chunk_rank == expected_rank:
                    score_multiplier = 3.0  # Strong boost for perfect match
                    if logger:
                        logger.step_debugging(
                            f"  Perfect match chunk {cid}: role={chunk_role}, rank={chunk_rank}, boost=3.0x"
                        )
                elif chunk_role == expected_role and chunk_rank and chunk_rank != expected_rank:
                    score_multiplier = 0.2  # Heavy penalty for wrong rank
                    if logger:
                        logger.step_debugging(
                            f"  Wrong rank penalty chunk {cid}: expected={expected_rank}, got={chunk_rank}, penalty=0.2x"
                        )
                elif chunk_role != expected_role:
                    score_multiplier = 0.5  # Penalty for wrong role

            # Only role specified
            elif expected_role and not expected_rank:
                if chunk_role == expected_role:
                    score_multiplier = 1.8  # Moderate boost for role match
                else:
                    score_multiplier = 0.5  # Penalty for wrong role

            # Only rank specified (e.g. typo without role)
            elif not expected_role and expected_rank:
                if chunk_rank == expected_rank:
                    score_multiplier = 2.0  # Boost for matching rank
                    if logger:
                        logger.step_debugging(
                            f"  Rank match chunk {cid}: rank={chunk_rank}, boost=2.0x"
                        )
                elif chunk_rank and chunk_rank != expected_rank:
                    score_multiplier = 0.2  # Penalty for wrong rank
                    if logger:
                        logger.step_debugging(
                            f"  Wrong rank penalty chunk {cid}: expected={expected_rank}, got={chunk_rank}, penalty=0.2x"
                        )

            adjusted_scores[cid] = score * score_multiplier
        else:
            adjusted_scores[cid] = score

    return adjusted_scores


def multi_hop_context(
    q: str,
    kb: str,
    emb_model,
    llm,
    load_index_fn: Callable,
    decompose_query_fn: Callable,
    hybrid_search_fn: Callable,
    rerank_passages_fn: Callable,
    hybrid_pool: int = 100,
    top_k: int = 5,
    session_id: Optional[str] = None,
    logger=None,
) -> List[Dict]:
    """Multi-hop reasoning: decompose complex query into sub-queries and aggregate results"""
    if logger:
        logger.start_timer("multi_hop")

    index, chunks, bm25 = load_index_fn(kb)

    # Step 1: Decompose query into sub-queries
    subs = decompose_query_fn(llm, q)
    if logger:
        logger.retrieval_performance(f"Multi-hop sub-queries: {subs}")

    bag, seen = [], set()
    for s in subs:
        cands = hybrid_search_fn(
            s,
            index,
            bm25,
            chunks,
            emb_model,
            top_k=top_k,
            pool=hybrid_pool,
            session_id=session_id,
        )
        cands = rerank_passages_fn(s, cands, top_k=min(3, top_k), session_id=session_id)
        for c in cands:
            uid = (
                c["meta"].get("source"),
                c["meta"].get("order"),
                c["meta"].get("chunk_index", 0),
            )
            if uid not in seen:
                bag.append(c)
                seen.add(uid)
    out = bag[: max(6, top_k)]

    if logger:
        mhop_time = logger.end_timer("multi_hop", log_result=False)
        logger.retrieval_performance(f"Multi-hop merged context items: {len(out)}")
        logger.timing_benchmark(f"Multi-hop total time: {mhop_time:.3f}s")
        # Track metrics
        logger.track_metric("multihop_time", mhop_time, "performance")
        logger.track_metric("subqueries_count", len(subs), "retrieval")
        logger.track_metric("merged_contexts", len(out), "retrieval")

    return out
