"""route() must compute live_kb_count in a single candidate pass.

route() historically scored candidates once via _score_candidates, then looped
the candidate KBs AGAIN (re-fetching descriptors) just to count go_live KBs.
Between the two loops the descriptor set could change (TOCTOU), and the second
pass duplicated work. The count must be derived from the same single pass, so
_list_candidate_kbs is iterated exactly once per route() call. The routing
decision must be byte-for-byte unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _unit(values):
    arr = np.array(values, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    return (arr / norm).tolist() if norm else arr.tolist()


class FakeEmbedding:
    def __init__(self, vectors):
        self.vectors = {k: _unit(v) for k, v in vectors.items()}

    def encode(self, text, **_kwargs):
        if isinstance(text, list):
            return [self.encode(item) for item in text]
        return self.vectors[text]


@dataclass
class FakeManager:
    descriptors: dict

    def list_kbs(self):
        return sorted(self.descriptors.keys())

    def get_descriptor(self, kb_name):
        d = self.descriptors.get(kb_name)
        return dict(d) if d is not None else None

    def set_descriptor_vector(self, kb_name, vector, *a, **k):
        self.descriptors[kb_name]["descriptor_vector"] = list(vector)
        return True


def _router():
    from core.kb_router import KBRouter

    mgr = FakeManager(
        {
            "a": {"go_live": True, "descriptor_vector": _unit([1, 0]), "embedding_model_hash": "H"},
            "b": {"go_live": True, "descriptor_vector": _unit([0.2, 0.8]), "embedding_model_hash": "H"},
        }
    )
    return KBRouter(FakeEmbedding({"q": [1, 0]}), mgr, current_embedding_model_hash="H")


def test_route_lists_candidate_kbs_once():
    router = _router()
    calls = {"n": 0}
    original = router._list_candidate_kbs

    def counting():
        calls["n"] += 1
        return original()

    router._list_candidate_kbs = counting
    router.route("q", query_embedding=np.array([1, 0], dtype=np.float32))

    assert calls["n"] == 1, f"_list_candidate_kbs iterated {calls['n']} times, expected 1"


def test_route_decision_unchanged():
    router = _router()
    decision = router.route("q", query_embedding=np.array([1, 0], dtype=np.float32))
    assert decision.kb_name == "a"
