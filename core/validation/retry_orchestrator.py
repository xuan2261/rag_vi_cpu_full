"""Validate-and-retry orchestrator (Phase 04 split).

Wires citation/hallucination signals into a single decision: keep, retry
with simplified prompt, or fall back to extracting key lines from the
retrieved context items.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List

from core.validation.response_validator_core import get_response_validator

logger = logging.getLogger(__name__)


def validate_and_retry_response(
    ans: str,
    context: str,
    question: str,
    ctx_items: List[Dict],
    llm: Any,
    config: Any,
    clean_response_text: Callable[[str], str],
    nice_title: Callable[[str], str],
) -> str:
    """Validate LLM response and retry/fallback if invalid.

    Shared logic for both streaming and non-streaming endpoints.
    Flow: validate -> retry with simple prompt -> fallback extract from context.
    """
    validator = get_response_validator()
    validation = validator.validate(ans, context=context, question=question)
    # Groundedness is a soft signal: a well-formed but ungrounded answer is
    # is_valid=True yet should still attempt a retry (decision 2026-05-30:
    # soft-warning + retry, not hard-invalidation).
    if validation.is_valid and validation.is_grounded:
        return ans

    if not validation.is_valid:
        logger.warning("Response quality issues: %s", validation.issues)
    if not validation.is_grounded:
        logger.warning(
            "Low groundedness (score=%.3f) — answer poorly supported by context",
            validation.groundedness_score,
        )

    top_rerank_score = max(
        (item.get("rerank_score", item.get("score", 0)) for item in ctx_items),
        default=0,
    )
    is_echo = any("Echo" in issue for issue in validation.issues)
    is_ungrounded = (not validation.is_grounded) and len(ctx_items) > 0
    is_false_not_found = (
        validator._is_not_found_response(ans)
        and top_rerank_score > 0.9
        and len(ctx_items) > 0
    )
    is_missing_citations = (
        any("Missing citations" in i for i in validation.issues)
        and top_rerank_score > 0.7
        and len(ctx_items) > 0
    )

    is_hallucinated_article = False
    if ctx_items:
        passages_articles = [
            item.get("meta", {}).get("article", "") for item in ctx_items
        ]
        article_check = validator.validate_article_references(ans, passages_articles)
        if not article_check["valid"]:
            is_hallucinated_article = True
            logger.warning(
                "Hallucinated articles detected: %s", article_check["hallucinated"]
            )

    if not (is_echo or is_false_not_found or is_missing_citations or is_hallucinated_article or is_ungrounded):
        return ans

    reasons = []
    if is_false_not_found:
        reasons.append("false not-found")
    if is_echo:
        reasons.append("echo response")
    if is_missing_citations:
        reasons.append("missing citations")
    if is_hallucinated_article:
        reasons.append("hallucinated articles")
    if is_ungrounded:
        reasons.append("low groundedness")
    logger.warning("Retrying due to %s", ", ".join(reasons))

    try:
        retry_sys = (
            "Bạn là trợ lý tra cứu tài liệu. "
            "Đọc thông tin bên dưới và trả lời câu hỏi. "
            "KHÔNG được lặp lại câu hỏi. "
            "Chỉ trả lời nội dung, liệt kê các điểm chính."
        )
        retry_prompt = (
            f"Thông tin:\n{context}\n\n"
            f"Hỏi: {question}\n\n"
            f"Hãy liệt kê các điểm chính từ thông tin trên để trả lời câu hỏi."
        )
        retry_result = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": retry_sys},
                {"role": "user", "content": retry_prompt},
            ],
            temperature=0.05,
            max_tokens=min(512, config.MAX_TOKENS),
            top_p=config.TOP_P,
            repeat_penalty=1.15,
        )
        retry_ans = clean_response_text(
            retry_result["choices"][0]["message"]["content"].strip()
        )
        retry_validation = validator.validate(retry_ans, context=context, question=question)
        retry_is_echo = any("Echo" in i for i in retry_validation.issues)
        retry_is_not_found = validator._is_not_found_response(retry_ans)
        if not retry_is_echo and not retry_is_not_found and len(retry_ans) > len(question) * 2:
            logger.info("Retry succeeded: %d chars", len(retry_ans))
            return retry_ans
    except Exception as retry_err:
        logger.warning("Retry failed: %s", retry_err)

    return _build_fallback_answer(ctx_items, nice_title)


def _build_fallback_answer(ctx_items: List[Dict], nice_title: Callable[[str], str]) -> str:
    fallback_parts: List[str] = []
    fallback_sources: List[str] = []
    idx = 0
    for item in ctx_items:
        score = item.get("rerank_score", item.get("score", 1.0))
        if score < 0.01:
            continue
        idx += 1
        article_title = item["meta"].get("article_title", "")
        text = item["text"]
        lines = text.split("\n")
        key_lines: List[str] = []
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            if (
                stripped.startswith(("•", "-", "*"))
                or (len(stripped) > 1 and stripped[0].isdigit() and stripped[1] in ".)")
                or stripped.startswith("Điều")
                or ":" in stripped[:40]
            ):
                key_lines.append(stripped)
        excerpt = "\n".join(key_lines[:10]) if key_lines else (
            text[:500] + ("..." if len(text) > 500 else "")
        )
        header = f"**{article_title}** [{idx}]" if article_title else f"[{idx}]"
        fallback_parts.append(f"{header}\n{excerpt}")
        fallback_sources.append(f"[{idx}] {nice_title(item['meta']['source'])}")

    if fallback_parts:
        return (
            "Theo tài liệu:\n\n"
            + "\n\n".join(fallback_parts)
            + "\n\n**Nguồn:**\n"
            + "\n".join(fallback_sources)
        )
    return ""


__all__ = [
    "validate_and_retry_response",
    "_build_fallback_answer",
]
