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
    answer, _feedback = validate_response_with_feedback(
        ans=ans,
        context=context,
        question=question,
        ctx_items=ctx_items,
        llm=llm,
        config=config,
        clean_response_text=clean_response_text,
        nice_title=nice_title,
    )
    return answer


def validate_response_with_feedback(
    ans: str,
    context: str,
    question: str,
    ctx_items: List[Dict],
    llm: Any,
    config: Any,
    clean_response_text: Callable[[str], str],
    nice_title: Callable[[str], str],
) -> tuple[str, dict]:
    """Validate response and return both final answer and bounded feedback."""
    validator = get_response_validator()
    validation = validator.validate(ans, context=context, question=question)
    feedback = {
        "attempted": False,
        "final_action": "keep",
        "reasons": [],
        "issues": list(validation.issues),
        "grounded": bool(validation.is_grounded),
        "groundedness_score": round(float(validation.groundedness_score or 0), 4),
    }
    # Groundedness is a soft signal: a well-formed but ungrounded answer is
    # is_valid=True yet should still attempt a retry (decision 2026-05-30:
    # soft-warning + retry, not hard-invalidation).
    if validation.is_valid and validation.is_grounded:
        return ans, feedback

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
    # Token-overlap groundedness is unreliable for very short answers, so a terse
    # correct answer must not be replaced on the groundedness signal alone.
    from core.validation.hallucination_check import (
        MIN_GROUNDEDNESS_TOKENS,
        count_content_tokens,
    )
    is_ungrounded = (
        (not validation.is_grounded)
        and len(ctx_items) > 0
        and count_content_tokens(ans) >= MIN_GROUNDEDNESS_TOKENS
    )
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
    is_high_hallucination = validation.hallucination_risk == "high"

    is_hallucinated_article = False
    if ctx_items:
        passages_articles = [item.get("meta", {}).get("article", "") for item in ctx_items]
        passages_text = [item.get("text", "") for item in ctx_items]
        article_check = validator.validate_article_references(
            ans, passages_articles, passages_text=passages_text
        )
        if not article_check["valid"]:
            is_hallucinated_article = True
            feedback["article_hallucinated"] = article_check["hallucinated"]
            logger.warning(
                "Hallucinated articles detected: %s", article_check["hallucinated"]
            )

    if not (
        is_echo
        or is_false_not_found
        or is_missing_citations
        or is_hallucinated_article
        or is_ungrounded
        or is_high_hallucination
    ):
        return ans, feedback

    reasons = []
    if is_false_not_found:
        reasons.append("false not-found")
        feedback["reasons"].append("false_not_found")
    if is_echo:
        reasons.append("echo response")
        feedback["reasons"].append("echo")
    if is_missing_citations:
        reasons.append("missing citations")
        feedback["reasons"].append("missing_citations")
    if is_hallucinated_article:
        reasons.append("hallucinated articles")
        feedback["reasons"].append("hallucinated_article")
    if is_ungrounded:
        reasons.append("low groundedness")
        feedback["reasons"].append("low_groundedness")
    if is_high_hallucination:
        reasons.append("high hallucination")
        feedback["reasons"].append("high_hallucination")
    feedback["attempted"] = True
    logger.warning("Retrying due to %s", ", ".join(reasons))

    skip_retry_for_missing_citations = (
        is_missing_citations
        and not (
            is_echo
            or is_false_not_found
            or is_hallucinated_article
            or is_ungrounded
            or is_high_hallucination
        )
        and top_rerank_score > 0.9
    )
    if skip_retry_for_missing_citations:
        logger.info(
            "Skipping LLM retry for missing citations with strong context "
            "(top_rerank_score=%.3f)",
            top_rerank_score,
        )
        feedback["retry_skipped"] = "missing_citations_strong_context"
        feedback["final_action"] = "fallback"
        return _build_fallback_answer(ctx_items, nice_title), feedback

    try:
        retry_sys = (
            "Bạn là trợ lý tra cứu tài liệu. "
            "Đọc thông tin bên dưới và trả lời câu hỏi. "
            "KHÔNG được lặp lại câu hỏi. "
            "Chỉ trả lời nội dung, liệt kê các điểm chính và trích dẫn nguồn dạng [1], [2]."
        )
        retry_prompt = (
            f"Thông tin:\n{context}\n\n"
            f"Hỏi: {question}\n\n"
            f"Hãy liệt kê các điểm chính từ thông tin trên để trả lời câu hỏi, kèm trích dẫn [1], [2] tương ứng."
        )
        from core.model_initializer import call_llm_locked
        retry_result = call_llm_locked(llm,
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
        retry_article_valid = True
        if ctx_items:
            retry_article_valid = validator.validate_article_references(
                retry_ans,
                [item.get("meta", {}).get("article", "") for item in ctx_items],
                passages_text=[item.get("text", "") for item in ctx_items],
            )["valid"]
        if (
            retry_validation.is_valid
            and retry_validation.is_grounded
            and retry_article_valid
            and not retry_is_echo
            and not retry_is_not_found
            and len(retry_ans) > len(question) * 2
        ):
            logger.info("Retry succeeded: %d chars", len(retry_ans))
            feedback["final_action"] = "retry"
            feedback["retry_valid"] = True
            return retry_ans, feedback
        feedback["retry_valid"] = False
    except Exception as retry_err:
        logger.warning("Retry failed: %s", retry_err)

    feedback["final_action"] = "fallback"
    return _build_fallback_answer(ctx_items, nice_title), feedback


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
    "validate_response_with_feedback",
    "_build_fallback_answer",
]
