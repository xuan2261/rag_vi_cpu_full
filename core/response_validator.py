"""
Response Validator - Validate LLM responses for quality.

Checks:
- Citation presence
- Format compliance
- Hallucination indicators
- Retry/fallback for invalid responses (shared by streaming + non-streaming)
"""

import re
import logging
import threading
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of response validation."""
    is_valid: bool
    has_citations: bool
    citation_count: int
    has_structured_format: bool
    hallucination_risk: str  # "low", "medium", "high"
    issues: List[str]


class ResponseValidator:
    """Validate LLM responses for quality and compliance."""

    # Patterns
    CITATION_PATTERN = re.compile(r'\[(\d+)\]')
    SOURCE_SECTION_PATTERN = re.compile(r'(?:Nguồn|Nguon|Nguồn tham khảo|Căn cứ|Can cu):', re.IGNORECASE)
    STRUCTURED_HEADERS = [
        "**Tra loi:**",
        "**Trả lời:**",
        "**Chi tiet:**",
        "**Chi tiết:**",
        "**Nguon:**",
        "**Nguồn:**",
        "**Can cu phap ly:**",
        "**Căn cứ pháp lý:**",
        "**Giai thich:**",
        "**Giải thích:**",
        "**Ket luan:**",
        "**Kết luận:**",
    ]

    # Hallucination indicators (Vietnamese without diacritics for broader matching)
    HALLUCINATION_PHRASES = [
        "co the la",
        "có thể là",
        "co le",
        "có lẽ",
        "theo toi biet",
        "theo tôi biết",
        "thong thuong",
        "thông thường",
        "mot cach tong quat",
        "một cách tổng quát",
        "noi chung",
        "nói chung",
        "thuong thi",
        "thường thì",
        "theo kinh nghiem",
        "theo kinh nghiệm",
    ]

    # Valid "not found" responses
    NOT_FOUND_PHRASES = [
        "khong tim thay",
        "không tìm thấy",
        "khong co thong tin",
        "không có thông tin",
        "khong du can cu",
        "không đủ căn cứ",
        "khong tim thay trong tai lieu",
        "không tìm thấy trong tài liệu",
    ]

    def validate(self, response: str, context: str = "", question: str = "") -> ValidationResult:
        """
        Validate a response for quality.

        Args:
            response: The LLM response to validate
            context: Original context (optional, for cross-check)
            question: Original question (optional, for echo detection)

        Returns:
            ValidationResult with detailed analysis
        """
        issues = []

        # Check echo/repeat (LLM just repeats the question)
        if question and self._is_echo_response(response, question):
            issues.append("Echo response detected - LLM repeated the question")

        # Check citations
        has_citations, citation_count = self._check_citations(response)
        if not has_citations and not self._is_not_found_response(response):
            issues.append("Missing citations")

        # Check structured format
        has_structured_format = self._check_structured_format(response)
        if not has_structured_format:
            issues.append("Response lacks structured format")

        # Check hallucination risk
        hallucination_risk = self._assess_hallucination_risk(response, context)
        if hallucination_risk == "high":
            issues.append("High hallucination risk detected")

        is_valid = len(issues) == 0 or self._is_not_found_response(response)

        return ValidationResult(
            is_valid=is_valid,
            has_citations=has_citations,
            citation_count=citation_count,
            has_structured_format=has_structured_format,
            hallucination_risk=hallucination_risk,
            issues=issues,
        )

    def _check_citations(self, response: str) -> Tuple[bool, int]:
        """Check if response has citations."""
        matches = self.CITATION_PATTERN.findall(response)
        return len(matches) > 0, len(matches)

    def _check_structured_format(self, response: str) -> bool:
        """Check if response follows structured format."""
        for header in self.STRUCTURED_HEADERS:
            if header.lower() in response.lower():
                return True
        return False

    def _assess_hallucination_risk(self, response: str, context: str) -> str:
        """Assess hallucination risk level."""
        response_lower = response.lower()

        # Count hallucination phrases
        phrase_count = sum(
            1 for phrase in self.HALLUCINATION_PHRASES
            if phrase in response_lower
        )

        if phrase_count >= 3:
            return "high"
        elif phrase_count >= 1:
            return "medium"
        return "low"

    def _is_echo_response(self, response: str, question: str) -> bool:
        """Check if LLM just echoed/repeated the question instead of answering."""
        # Strip formatting markers from response
        clean_response = re.sub(r'\*\*[^*]+\*\*', '', response).strip()
        # Remove citation markers [n]
        clean_response = re.sub(r'\[\d+\]', '', clean_response).strip()
        # Remove common prefixes
        for prefix in ["Tra loi:", "Trả lời:", "Nguon:", "Nguồn:"]:
            clean_response = clean_response.replace(prefix, "").strip()

        clean_question = question.strip().rstrip("?").strip()

        if not clean_response or not clean_question:
            return False

        # Check if cleaned response is essentially just the question
        response_lower = clean_response.lower().strip()
        question_lower = clean_question.lower().strip()

        # Direct echo: response contains only the question (+ minor formatting)
        if question_lower in response_lower and len(response_lower) < len(question_lower) * 2:
            return True

        # Very short response that matches question pattern
        if len(clean_response) < len(question) * 1.5 and question_lower in response_lower:
            return True

        return False

    def _is_not_found_response(self, response: str) -> bool:
        """Check if response is a valid 'not found' response."""
        response_lower = response.lower()
        return any(phrase in response_lower for phrase in self.NOT_FOUND_PHRASES)

    def validate_citation_range(self, response: str, num_passages: int) -> dict:
        """Validate that citation numbers in response are within range.

        Args:
            response: LLM response text
            num_passages: Number of passages provided as context

        Returns:
            dict: {valid: bool, citation_numbers: list, out_of_range: list}
        """
        matches = self.CITATION_PATTERN.findall(response)
        citation_numbers = sorted(set(int(m) for m in matches))

        if not citation_numbers:
            return {"valid": True, "citation_numbers": [], "out_of_range": []}

        out_of_range = [n for n in citation_numbers if n < 1 or n > num_passages]

        return {
            "valid": len(out_of_range) == 0,
            "citation_numbers": citation_numbers,
            "out_of_range": out_of_range,
        }

    _ARTICLE_RE = re.compile(r'Điều\s+(\d+)')

    def validate_article_references(self, response: str, passages_articles: list) -> dict:
        """Validate that article numbers in response exist in passages.

        Catches hallucinated references like 'Điều 85' when passages only have 'Điều 7'.

        Args:
            response: LLM response text
            passages_articles: List of article titles from passages (e.g., ["Điều 7. ..."])

        Returns:
            dict: {valid: bool, referenced: list, hallucinated: list}
        """
        # Extract article numbers from response
        response_articles = set(int(m) for m in self._ARTICLE_RE.findall(response))
        if not response_articles:
            return {"valid": True, "referenced": [], "hallucinated": []}

        # Extract article numbers from passages
        passage_article_nums = set()
        for art in passages_articles:
            for m in self._ARTICLE_RE.findall(str(art)):
                passage_article_nums.add(int(m))

        hallucinated = sorted(
            f"Điều {n}" for n in response_articles if n not in passage_article_nums
        )

        return {
            "valid": len(hallucinated) == 0,
            "referenced": sorted(f"Điều {n}" for n in response_articles),
            "hallucinated": hallucinated,
        }


# Singleton with thread-safe initialization
_validator: Optional[ResponseValidator] = None
_validator_lock = threading.Lock()


def get_response_validator() -> ResponseValidator:
    """Get singleton ResponseValidator instance (thread-safe)."""
    global _validator
    if _validator is None:
        with _validator_lock:
            if _validator is None:
                _validator = ResponseValidator()
    return _validator


def reset_response_validator() -> None:
    """Reset singleton instance (for testing)."""
    global _validator
    with _validator_lock:
        _validator = None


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
    Flow: validate → retry with simple prompt → fallback extract from context.

    Args:
        ans: LLM response to validate
        context: Formatted context string
        question: Original user question
        ctx_items: Raw context items for fallback extraction
        llm: LLM instance for retry generation
        config: RAGConfig instance
        clean_response_text: Text cleaning function
        nice_title: Title formatting function

    Returns:
        Validated (or retried/fallback) answer string
    """
    validator = get_response_validator()
    validation = validator.validate(ans, context=context, question=question)

    if validation.is_valid:
        return ans

    logger.warning("Response quality issues: %s", validation.issues)

    # Determine if retry is warranted
    top_rerank_score = max(
        (item.get("rerank_score", item.get("score", 0)) for item in ctx_items),
        default=0,
    )
    is_echo = any("Echo" in issue for issue in validation.issues)
    is_false_not_found = (
        validator._is_not_found_response(ans)
        and top_rerank_score > 0.9
        and len(ctx_items) > 0
    )

    # Fix C: Also retry when citations missing (but good context exists)
    is_missing_citations = (
        any("Missing citations" in i for i in validation.issues)
        and top_rerank_score > 0.7
        and len(ctx_items) > 0
    )

    # Fix C: Check for hallucinated article numbers
    is_hallucinated_article = False
    if ctx_items:
        passages_articles = [
            item.get("meta", {}).get("article", "") for item in ctx_items
        ]
        article_check = validator.validate_article_references(ans, passages_articles)
        if not article_check["valid"]:
            is_hallucinated_article = True
            logger.warning("Hallucinated articles detected: %s", article_check["hallucinated"])

    if not (is_echo or is_false_not_found or is_missing_citations or is_hallucinated_article):
        return ans  # Non-critical issues, return as-is

    # Retry with simplified prompt
    reasons = []
    if is_false_not_found: reasons.append("false not-found")
    if is_echo: reasons.append("echo response")
    if is_missing_citations: reasons.append("missing citations")
    if is_hallucinated_article: reasons.append("hallucinated articles")
    retry_reason = ", ".join(reasons)
    logger.warning("Retrying due to %s", retry_reason)
    try:
        retry_sys = (
            "Bạn là trợ lý tra cứu tài liệu. Đọc thông tin bên dưới và trả lời câu hỏi. "
            "KHÔNG được lặp lại câu hỏi. Chỉ trả lời nội dung, liệt kê các điểm chính."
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

    # Fallback: extract key lines from context items
    return _build_fallback_answer(ctx_items, nice_title)


def _build_fallback_answer(ctx_items: List[Dict], nice_title: Callable[[str], str]) -> str:
    """Build fallback answer by extracting key lines from context items."""
    fallback_parts = []
    fallback_sources = []
    idx = 0

    for item in ctx_items:
        score = item.get("rerank_score", item.get("score", 1.0))
        if score < 0.01:
            continue
        idx += 1
        article_title = item["meta"].get("article_title", "")
        text = item["text"]
        lines = text.split("\n")

        # Extract structured/key lines
        key_lines = []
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
