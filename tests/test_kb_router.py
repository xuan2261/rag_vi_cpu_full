"""Phase 3 — KB Auto-Routing: core router tests."""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import pytest


def _unit(values):
    arr = np.array(values, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    return (arr / norm).tolist() if norm else arr.tolist()


class FakeEmbedding:
    def __init__(self, vectors):
        self.vectors = {k: _unit(v) for k, v in vectors.items()}
        self.calls = []

    def encode(self, text, **_kwargs):
        if isinstance(text, list):
            return [self.encode(item) for item in text]
        self.calls.append(text)
        return self.vectors[text]


@dataclass
class FakeManager:
    descriptors: dict
    infos: dict | None = None

    def __post_init__(self):
        self.saved_vectors = {}
        if self.infos is None:
            self.infos = {}

    def list_kbs(self):
        return sorted(self.descriptors.keys())

    def get_descriptor(self, kb_name):
        descriptor = self.descriptors.get(kb_name)
        return dict(descriptor) if descriptor is not None else None

    def get_kb_info(self, kb_name):
        return self.infos.get(kb_name)

    def set_descriptor_vector(self, kb_name, vector, *args, **kwargs):
        self.saved_vectors[kb_name] = list(vector)
        self.descriptors[kb_name]["descriptor_vector"] = list(vector)
        return True


def test_score_candidates_returns_sorted_by_similarity():
    from core.kb_router import KBRouter

    emb = FakeEmbedding({"query": [1, 0]})
    mgr = FakeManager(
        {
            "b": {"go_live": True, "descriptor_vector": _unit([0.8, 0.2]), "embedding_model_hash": "HASH_TEST"},
            "a": {"go_live": True, "descriptor_vector": _unit([1, 0]), "embedding_model_hash": "HASH_TEST"},
        }
    )
    scores = KBRouter(emb, mgr, current_embedding_model_hash="HASH_TEST")._score_candidates(np.array([1, 0], dtype=np.float32))
    assert [item.kb_name for item in scores] == ["a", "b"]
    assert scores[0].similarity > scores[1].similarity


def test_score_candidates_skips_go_live_false_kbs():
    from core.kb_router import KBRouter

    mgr = FakeManager(
        {
            "live": {"go_live": True, "descriptor_vector": _unit([1, 0]), "embedding_model_hash": "HASH_TEST"},
            "draft": {"go_live": False, "descriptor_vector": _unit([0, 1])},
        }
    )
    scores = KBRouter(FakeEmbedding({"q": [1, 0]}), mgr, current_embedding_model_hash="HASH_TEST")._score_candidates(
        np.array([1, 0], dtype=np.float32)
    )
    assert [item.kb_name for item in scores] == ["live"]


def test_score_candidates_recomputes_when_descriptor_vector_missing():
    from core.kb_router import KBRouter
    from core.kb_descriptor import DescriptorBuilder
    from core.kb_pkg.models import KBMetadata

    metadata_dict = {
        "name": "kb", "display_name": "Quy chế đào tạo",
        "description": "Quy định học vụ", "created_at": "2026-01-01T00:00:00",
        "updated_at": "2026-01-01T00:00:00", "embedding_model_name": "bge",
        "embedding_model_path": "/m", "embedding_model_hash": "h",
        "embedding_dimension": 2, "total_documents": 1, "total_chunks": 1,
        "total_size_bytes": 1, "sample_queries": ["Điều kiện tốt nghiệp?"] * 8,
        "tags": ["hoc-vu"], "go_live": True,
    }
    mgr = FakeManager(
        {"kb": {"go_live": True, "descriptor_vector": None, "embedding_model_hash": "h"}},
        infos={"kb": {"metadata": metadata_dict}},
    )
    metadata = KBMetadata.from_dict(mgr.infos["kb"]["metadata"])
    descriptor_text = DescriptorBuilder.compute_descriptor_text(metadata)
    emb = FakeEmbedding({"query": [1, 0], descriptor_text: [1, 0]})
    scores = KBRouter(emb, mgr, current_embedding_model_hash="h")._score_candidates(np.array([1, 0], dtype=np.float32))
    assert scores[0].kb_name == "kb"
    assert "kb" in mgr.saved_vectors


def test_decide_returns_expected_3_zone_modes():
    from core.kb_router import CandidateScore, KBRouter, RoutingMode

    router = KBRouter(FakeEmbedding({"q": [1, 0]}), FakeManager({}))
    assert router._decide(
        [CandidateScore("a", 0.80), CandidateScore("b", 0.60)]
    ).mode == RoutingMode.SILENT
    assert router._decide(
        [CandidateScore("a", 0.80), CandidateScore("b", 0.70)]
    ).mode == RoutingMode.BADGE
    assert router._decide(
        [CandidateScore("a", 0.80), CandidateScore("b", 0.77)]
    ).mode == RoutingMode.RERANK_TIEBREAK
    assert router._decide(
        [CandidateScore("a", 0.20), CandidateScore("b", 0.19)]
    ).mode == RoutingMode.DISAMBIGUATE


def test_decide_handles_degenerate_candidate_counts():
    from core.kb_router import CandidateScore, KBRouter, RoutingMode

    router = KBRouter(FakeEmbedding({"q": [1, 0]}), FakeManager({}))
    assert router._decide([CandidateScore("only", 0.40)]).mode == RoutingMode.SILENT
    with pytest.raises(ValueError, match="No go_live KB"):
        router._decide([])


def test_route_full_pipeline_and_top3_debug():
    from core.kb_router import KBRouter, RoutingMode

    mgr = FakeManager(
        {
            "a": {"go_live": True, "descriptor_vector": _unit([1, 0]), "embedding_model_hash": "HASH_TEST"},
            "b": {"go_live": True, "descriptor_vector": _unit([0.5, 0.866]), "embedding_model_hash": "HASH_TEST"},
            "c": {"go_live": True, "descriptor_vector": _unit([0.1, 0.9]), "embedding_model_hash": "HASH_TEST"},
            "d": {"go_live": True, "descriptor_vector": _unit([0, 1]), "embedding_model_hash": "HASH_TEST"},
        }
    )
    decision = KBRouter(FakeEmbedding({"query": [1, 0]}), mgr, current_embedding_model_hash="HASH_TEST").route("query")
    assert decision.kb_name == "a"
    assert decision.mode == RoutingMode.SILENT
    assert len(decision.top3_candidates) == 3
    assert decision.margin > 0


def test_route_uses_cached_query_embedding_and_no_short_query_bm25():
    from core.kb_router import KBRouter

    emb = FakeEmbedding({"x": [1, 0]})
    mgr = FakeManager({"kb": {"go_live": True, "descriptor_vector": _unit([1, 0]), "embedding_model_hash": "HASH_TEST"}})
    decision = KBRouter(emb, mgr, current_embedding_model_hash="HASH_TEST").route("x", query_embedding=np.array([1, 0]))
    assert decision.kb_name == "kb"
    assert emb.calls == []


def test_score_candidates_recomputes_mismatched_vector_dimension():
    from core.kb_descriptor import DescriptorBuilder
    from core.kb_pkg.models import KBMetadata
    from core.kb_router import KBRouter

    metadata_dict = {
        "name": "kb", "display_name": "KB", "description": "Desc",
        "created_at": "2026-01-01T00:00:00", "updated_at": "2026-01-01T00:00:00",
        "embedding_model_name": "bge", "embedding_model_path": "/m",
        "embedding_model_hash": "h", "embedding_dimension": 2,
        "total_documents": 1, "total_chunks": 1, "total_size_bytes": 1,
        "sample_queries": ["Câu hỏi?"] * 8, "go_live": True,
    }
    text = DescriptorBuilder.compute_descriptor_text(KBMetadata.from_dict(metadata_dict))
    mgr = FakeManager(
        {"kb": {"go_live": True, "descriptor_vector": [1, 0, 0], "embedding_model_hash": "h"}},
        infos={"kb": {"metadata": metadata_dict}},
    )
    scores = KBRouter(FakeEmbedding({text: [1, 0]}), mgr, current_embedding_model_hash="h")._score_candidates(
        np.array([1, 0], dtype=np.float32)
    )
    assert scores[0].kb_name == "kb"
    assert len(mgr.saved_vectors["kb"]) == 2


def test_route_latency_under_50ms_for_n_20_kbs():
    from core.kb_router import KBRouter
    descriptors = {
        f"kb{i}": {"go_live": True, "descriptor_vector": _unit([1, i / 100]), "embedding_model_hash": "HASH_TEST"}
        for i in range(20)
    }
    start = time.perf_counter()
    KBRouter(FakeEmbedding({"query": [1, 0]}), FakeManager(descriptors), current_embedding_model_hash="HASH_TEST").route("query")
    assert (time.perf_counter() - start) * 1000 < 50
