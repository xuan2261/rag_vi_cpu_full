"""crag_lite_filter must not mutate the caller's document dicts.

The filter attached the computed relevance score by writing
``doc["crag_score"] = score`` directly onto the input dicts, which are shared
with the rest of the retrieval pipeline. It must score on shallow copies (as
the RRF fusion stage does) so callers see their inputs unchanged.
"""

from __future__ import annotations


class FakeLLM:
    """LLM stub whose grading output is irrelevant to mutation checking."""

    def create_chat_completion(self, *a, **k):
        return {"choices": [{"message": {"content": "0.9"}}]}


def test_crag_lite_filter_does_not_mutate_input():
    from core.crag_evaluation import crag_lite_filter

    docs = [
        {"text": "Điều 5 quy định phạm vi áp dụng.", "meta": {"article": "Điều 5"}},
        {"text": "Điều 7 quy định miễn trừ.", "meta": {"article": "Điều 7"}},
    ]
    snapshot = [dict(d) for d in docs]

    crag_lite_filter(FakeLLM(), "phạm vi áp dụng", docs, threshold=0.0)

    for original, after in zip(snapshot, docs):
        assert "crag_score" not in after, "crag_score leaked into caller dict"
        assert after == original, "input document dict was mutated"
