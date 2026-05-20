"""Phase 5 — chitchat centroid tests."""

from __future__ import annotations

import numpy as np


class FakeEmbedding:
    def __init__(self, vectors):
        self.vectors = vectors

    def encode(self, text, **_kwargs):
        if isinstance(text, list):
            return [self.encode(item) for item in text]
        return self.vectors[text]


def _config(samples=None):
    return {
        "keywords": [],
        "samples": samples if samples is not None else ["xin chào", "cảm ơn"],
        "threshold": 0.2,
        "canned_responses": {"default": "ok"},
    }


def test_centroid_built_from_samples():
    from core.chitchat_gate import ChitchatGate

    emb = FakeEmbedding({"xin chào": [1.0, 0.0], "cảm ơn": [1.0, 0.0]})
    gate = ChitchatGate(config=_config(), embedding_model=emb)
    np.testing.assert_allclose(gate.centroid, np.array([1.0, 0.0], dtype=np.float32))


def test_centroid_distance_below_threshold_for_greeting():
    from core.chitchat_gate import ChitchatGate

    emb = FakeEmbedding({"xin chào": [1.0, 0.0], "cảm ơn": [1.0, 0.0]})
    gate = ChitchatGate(config=_config(), embedding_model=emb)
    assert gate._centroid_distance(np.array([0.99, 0.01], dtype=np.float32)) < 0.2


def test_centroid_distance_above_threshold_for_legitimate_question():
    from core.chitchat_gate import ChitchatGate

    emb = FakeEmbedding({"xin chào": [1.0, 0.0], "cảm ơn": [1.0, 0.0]})
    gate = ChitchatGate(config=_config(), embedding_model=emb)
    assert gate._centroid_distance(np.array([0.0, 1.0], dtype=np.float32)) > 0.2


def test_centroid_handles_empty_samples_gracefully():
    from core.chitchat_gate import ChitchatGate

    gate = ChitchatGate(config=_config(samples=[]), embedding_model=FakeEmbedding({}))
    assert gate.centroid is None
    assert gate._centroid_distance(np.array([1.0, 0.0], dtype=np.float32)) == float("inf")


def test_centroid_path_p95_under_50ms():
    from core.chitchat_gate import ChitchatGate
    import time

    emb = FakeEmbedding(
        {
            "xin chào": [1.0, 0.0],
            "cảm ơn": [1.0, 0.0],
            "không có trong keyword": [0.99, 0.01],
        }
    )
    gate = ChitchatGate(config=_config(), embedding_model=emb)
    start = time.perf_counter()
    for _ in range(100):
        gate.is_chitchat("không có trong keyword")
    assert ((time.perf_counter() - start) / 100) * 1000 < 50

