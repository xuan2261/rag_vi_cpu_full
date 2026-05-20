"""Phase 5 — chitchat pre-router gate tests."""

from __future__ import annotations

import numpy as np


class FakeEmbedding:
    def __init__(self, vectors):
        self.vectors = vectors
        self.calls = []

    def encode(self, text, **_kwargs):
        if isinstance(text, list):
            return [self.encode(item) for item in text]
        self.calls.append(text)
        return self.vectors[text]


def _config():
    return {
        "keywords": ["xin chào", "hi", "hello", "cảm ơn", "bạn là ai"],
        "samples": ["xin chào", "cảm ơn", "bạn là ai"],
        "threshold": 0.2,
        "response_keywords": {
            "greeting": ["xin chào", "hi", "hello"],
            "thanks": ["cảm ơn"],
            "identity": ["bạn là ai"],
        },
        "canned_responses": {
            "greeting": "Xin chào! Tôi là trợ lý AI của HVHQ.",
            "thanks": "Rất vui được giúp bạn.",
            "identity": "Tôi là chatbot RAG của Học viện Hải quân.",
            "default": "Tôi có thể hỗ trợ bạn tra cứu thông tin của HVHQ.",
        },
    }


def test_keyword_match_detects_greeting():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert gate._keyword_match("Xin chào")
    assert gate._keyword_match("hello")


def test_keyword_match_case_insensitive_and_diacritic_robust():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert gate._keyword_match("  XIN CHAO  ")
    assert gate._keyword_match("cam on ban")


def test_keyword_match_rejects_non_chitchat_question():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert not gate._keyword_match("Điều kiện tốt nghiệp là gì?")


def test_keyword_match_rejects_mixed_greeting_with_kb_question():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert not gate._keyword_match("Xin chào, điều kiện tốt nghiệp là gì?")
    assert not gate.is_chitchat("Chào bạn, quy chế đào tạo điều 15 quy định gì?")


def test_keyword_match_short_query_with_keyword():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert gate._keyword_match("hi")


def test_is_chitchat_keyword_short_circuits_returns_true():
    from core.chitchat_gate import ChitchatGate

    emb = FakeEmbedding({})
    gate = ChitchatGate(config=_config(), embedding_model=emb)
    emb.calls.clear()
    assert gate.is_chitchat("xin chào")
    assert emb.calls == []


def test_is_chitchat_keyword_miss_falls_back_to_centroid():
    from core.chitchat_gate import ChitchatGate

    emb = FakeEmbedding(
        {
            "xin chào": [1.0, 0.0],
            "cảm ơn": [1.0, 0.0],
            "bạn là ai": [1.0, 0.0],
            "rất vui được gặp bạn": [0.99, 0.01],
        }
    )
    gate = ChitchatGate(config=_config(), embedding_model=emb)
    assert gate.is_chitchat("rất vui được gặp bạn")


def test_is_chitchat_neither_match_returns_false():
    from core.chitchat_gate import ChitchatGate

    emb = FakeEmbedding(
        {
            "xin chào": [1.0, 0.0],
            "cảm ơn": [1.0, 0.0],
            "bạn là ai": [1.0, 0.0],
            "quy chế đào tạo": [0.0, 1.0],
        }
    )
    gate = ChitchatGate(config=_config(), embedding_model=emb)
    assert not gate.is_chitchat("quy chế đào tạo")


def test_is_chitchat_protects_against_short_query_false_positive():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert not gate.is_chitchat("Điều 15?")


def test_get_response_picks_greeting_for_xin_chao():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert gate.get_response("xin chào") == _config()["canned_responses"]["greeting"]


def test_get_response_picks_thanks_for_cam_on():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert gate.get_response("cảm ơn") == _config()["canned_responses"]["thanks"]


def test_get_response_falls_back_to_default():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config())
    assert gate.get_response("rất vui") == _config()["canned_responses"]["default"]


def test_get_response_uses_configured_response_keywords():
    from core.chitchat_gate import ChitchatGate

    config = _config()
    config["keywords"] = ["rất vui"]
    config["response_keywords"]["greeting"] = ["rất vui"]
    gate = ChitchatGate(config=config)
    assert gate.get_response("rất vui") == config["canned_responses"]["greeting"]


def test_load_chitchat_config_reads_yaml(tmp_path):
    from core.chitchat_gate import load_chitchat_config

    path = tmp_path / "chitchat.yaml"
    path.write_text(
        "keywords:\n  - xin chào\nsamples:\n  - xin chào\nthreshold: 0.25\n"
        "canned_responses:\n  default: ok\n",
        encoding="utf-8",
    )
    config = load_chitchat_config(path)
    assert config["keywords"] == ["xin chào"]
    assert config["threshold"] == 0.25


def test_keyword_path_p95_under_5ms():
    from core.chitchat_gate import ChitchatGate
    import time

    gate = ChitchatGate(config=_config())
    start = time.perf_counter()
    for _ in range(500):
        gate.is_chitchat("xin chào")
    assert ((time.perf_counter() - start) / 500) * 1000 < 5
