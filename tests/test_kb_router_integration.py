"""Integration-style tests for KB router wiring and config."""

from __future__ import annotations

import math

import numpy as np


def _unit(values):
    arr = np.array(values, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    return (arr / norm).tolist() if norm else arr.tolist()


class FakeEmbedding:
    def __init__(self, vectors):
        self.vectors = {k: _unit(v) for k, v in vectors.items()}

    def encode(self, text, **_kwargs):
        return self.vectors[text]


class FakeManager:
    def __init__(self, descriptors):
        self.descriptors = descriptors

    def list_kbs(self):
        return sorted(self.descriptors)

    def get_descriptor(self, kb_name):
        return self.descriptors.get(kb_name)

    def get_kb_info(self, _kb_name):
        return None


def test_route_kb_public_contract_accepts_metadata_candidates():
    from core.kb_pkg.models import KBMetadata
    from core.kb_router import KBRouter

    metadata = KBMetadata(
        name="kb", display_name="KB", description="Desc",
        created_at="2026-01-01T00:00:00", updated_at="2026-01-01T00:00:00",
        embedding_model_name="bge", embedding_model_path="/m",
        embedding_model_hash="h", embedding_dimension=2,
        total_documents=1, total_chunks=1, total_size_bytes=1,
        sample_queries=["Câu hỏi?"] * 8, descriptor_vector=_unit([1, 0]),
        go_live=True,
    )
    decision = KBRouter(
        FakeEmbedding({"q": [1, 0]}), FakeManager({}), current_embedding_model_hash="h"
    ).route_kb("q", [metadata])
    assert decision.kb_name == "kb"


def test_route_kb_public_contract_applies_stale_hash_guard():
    from core.kb_pkg.models import KBMetadata
    from core.kb_router import KBRouter, NoLiveKBCandidates

    metadata = KBMetadata(
        name="kb", display_name="KB", description="Desc",
        created_at="2026-01-01T00:00:00", updated_at="2026-01-01T00:00:00",
        embedding_model_name="bge", embedding_model_path="/m",
        embedding_model_hash="old", embedding_dimension=2,
        total_documents=1, total_chunks=1, total_size_bytes=1,
        sample_queries=["Câu hỏi?"] * 8, descriptor_vector=_unit([1, 0]),
        go_live=True,
    )
    from core.kb_router import KBRouter, NoLiveKBCandidates, RoutingMode
    router = KBRouter(
        FakeEmbedding({"q": [1, 0]}), FakeManager({}),
        current_embedding_model_hash="new",
    )
    decision = router.route_kb("q", [metadata])
    assert decision.kb_name is None
    assert decision.mode == RoutingMode.DISAMBIGUATE


def test_app_config_persists_kb_router_thresholds(tmp_path):
    from core.app_config import AppConfigManager

    cfg = AppConfigManager(str(tmp_path / "app_config.json"))
    thresholds = cfg.get_kb_router_thresholds()
    assert math.isclose(thresholds["delta_high"], 0.15)
    assert cfg.update_kb_router_thresholds(delta_high=0.2) is True
    reloaded = AppConfigManager(str(tmp_path / "app_config.json"))
    assert math.isclose(reloaded.get_kb_router_thresholds()["delta_high"], 0.2)


def test_app_config_rejects_invalid_kb_router_thresholds(tmp_path):
    from core.app_config import AppConfigManager

    cfg = AppConfigManager(str(tmp_path / "app_config.json"))
    assert cfg.update_kb_router_thresholds(delta_low=0.2, delta_high=0.1) is False
    assert cfg.update_kb_router_thresholds(abs_floor=-0.1) is False


def test_init_app_state_sets_kb_router_when_dependencies_available():
    from routes.state import init_app_state

    emb = FakeEmbedding({"q": [1, 0]})
    from core.kb_descriptor import DescriptorBuilder
    emb_hash = DescriptorBuilder.compute_embedding_model_hash("")
    mgr = FakeManager({"kb": {"go_live": True, "descriptor_vector": _unit([1, 0]), "embedding_model_hash": emb_hash}})
    state = init_app_state(emb_loader=lambda _path=None: emb, kb_manager=mgr)
    assert state.kb_router.route("q").kb_name == "kb"


def test_router_skips_descriptor_when_embedding_hash_mismatches():
    from core.kb_router import KBRouter, NoLiveKBCandidates, RoutingMode
    from core.kb_descriptor import DescriptorBuilder

    mgr = FakeManager(
        {
            "kb": {
                "go_live": True,
                "descriptor_vector": _unit([1, 0]),
                "embedding_model_hash": "old",
            }
        }
    )
    router = KBRouter(
        FakeEmbedding({"q": [1, 0]}),
        mgr,
        current_embedding_model_hash="new",
    )
    decision = router.route("q")
    assert decision.kb_name is None
    assert decision.mode == RoutingMode.DISAMBIGUATE
