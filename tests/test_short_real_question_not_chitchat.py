"""A short real question must not be swallowed by the chitchat keyword gate.

The keyword matcher allows a small extra-word budget and matches keywords as
substrings. A single-letter-ish keyword like "hi" is a substring of "chi phí"
(cost), so "Chi phí?" fit inside the budget and was misclassified as the
greeting "hi". Questions carrying a question marker (?, "gì", "nào",
"bao nhiêu") are substantive and must not be treated as chitchat. Plain
greetings (no markers) must keep matching.
"""

from __future__ import annotations


def _config():
    return {
        "keywords": ["xin chào", "hi", "hello", "cảm ơn", "bạn là ai"],
        "samples": ["xin chào", "cảm ơn", "bạn là ai"],
        "threshold": 0.2,
        "response_keywords": {"greeting": ["xin chào", "hi", "hello"]},
        "canned_responses": {"default": "ok", "greeting": "hi there"},
    }


def test_short_real_question_not_classified_chitchat():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    # "hi" is a substring of "chi" — without a marker guard this matched.
    assert not gate._keyword_match("Chi phí?")
    assert not gate._keyword_match("Học phí bao nhiêu?")
    assert not gate._keyword_match("Điều kiện nào áp dụng?")


def test_plain_greetings_still_chitchat():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert gate._keyword_match("Xin chào")
    assert gate._keyword_match("hello")
    assert gate._keyword_match("hi")
    assert gate._keyword_match("cảm ơn bạn")
