"""A terse but otherwise valid answer must not be replaced solely because its
short token set scores as low-groundedness (token-overlap is statistically
unreliable for very short text). Genuinely ungrounded longer answers, and
answers failing other quality signals, must still be retried/replaced."""
from __future__ import annotations


class _Cfg:
    MAX_TOKENS = 512
    TOP_P = 0.9


def _ctx_item(score=0.95):
    return {
        "text": "Điều 9. Thi kết thúc học phần. Học viên đủ điều kiện dự thi.",
        "meta": {"source": "doc.docx", "article": "Điều 9. Thi kết thúc học phần"},
        "rerank_score": score,
    }


class _UnusedLLM:
    def create_chat_completion(self, **kwargs):
        raise AssertionError("a terse valid answer must not trigger a retry")


def test_terse_answer_not_replaced_on_groundedness_alone():
    from core.validation.retry_orchestrator import validate_response_with_feedback

    # Short answer whose content tokens barely overlap the context → scores as
    # low groundedness, but no echo / hallucinated article / high-hallucination
    # signal. Too few tokens for token-overlap to be a reliable signal.
    answer, feedback = validate_response_with_feedback(
        ans="Được phép tham dự [1].",
        context="Điều 9. Thi kết thúc học phần. Học viên đủ điều kiện dự thi.",
        question="Học viên có được dự thi không?",
        ctx_items=[_ctx_item()],
        llm=_UnusedLLM(),
        config=_Cfg(),
        clean_response_text=lambda text: text,
        nice_title=lambda source: source,
    )
    assert feedback["final_action"] == "keep"
    assert answer == "Được phép tham dự [1]."


def test_long_ungrounded_answer_still_replaced():
    from core.validation.retry_orchestrator import validate_response_with_feedback

    class _RetryLLM:
        def create_chat_completion(self, **kwargs):
            return {"choices": [{"message": {"content": "Theo Điều 9, học viên đủ điều kiện dự thi [1]."}}]}

    # A long answer almost none of whose content tokens appear in the context.
    long_ungrounded = (
        "Quy trình tuyển sinh đại học bao gồm nhiều giai đoạn phỏng vấn, "
        "kiểm tra năng khiếu thể thao và nộp hồ sơ trực tuyến qua cổng thông tin."
    )
    answer, feedback = validate_response_with_feedback(
        ans=long_ungrounded,
        context="Điều 9. Thi kết thúc học phần. Học viên đủ điều kiện dự thi.",
        question="Học viên có được dự thi không?",
        ctx_items=[_ctx_item()],
        llm=_RetryLLM(),
        config=_Cfg(),
        clean_response_text=lambda text: text,
        nice_title=lambda source: source,
    )
    assert feedback["attempted"] is True
    assert "low_groundedness" in feedback["reasons"]
