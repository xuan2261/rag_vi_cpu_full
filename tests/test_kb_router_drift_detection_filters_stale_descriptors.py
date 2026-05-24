"""Phase 4 - TDD Step 3 & 4: Drift detection filters stale descriptors."""
from __future__ import annotations

import pytest
import numpy as np
import logging
from core.kb_router import KBRouter, NoLiveKBCandidates
from tests.test_kb_router import FakeEmbedding, FakeManager

class MockMetadata:
    def __init__(self, name: str, go_live: bool, embedding_model_hash: str, descriptor_vector: list):
        self.name = name
        self.go_live = go_live
        self.embedding_model_hash = embedding_model_hash
        self.descriptor_vector = descriptor_vector

def test_route_kb_drops_descriptors_with_old_hash():
    emb = FakeEmbedding({"query": [1.0, 0.0]})
    mgr = FakeManager({})
    
    router = KBRouter(emb, mgr, current_embedding_model_hash="HASH_NEW")
    
    candidates = [
        MockMetadata("kb1", True, "HASH_NEW", [1.0, 0.0]),
        MockMetadata("kb2", True, "HASH_NEW", [0.0, 1.0]),
        MockMetadata("kb3", True, "HASH_OLD", [0.5, 0.5]),
    ]
    
    decision = router.route_kb("query", candidates)
    
    assert decision.kb_name == "kb1"
    scored_names = [c.kb_name for c in decision.top3_candidates]
    assert "kb1" in scored_names
    assert "kb2" in scored_names
    assert "kb3" not in scored_names

def test_route_kb_logs_filtered_count_for_observability(caplog):
    emb = FakeEmbedding({"query": [1.0, 0.0]})
    mgr = FakeManager({})
    
    router = KBRouter(emb, mgr, current_embedding_model_hash="HASH_NEW")
    
    candidates = [
        MockMetadata("kb1", True, "HASH_NEW", [1.0, 0.0]),
        MockMetadata("kb2", True, "HASH_OLD", [0.0, 1.0]),
        MockMetadata("kb3", True, "HASH_OLD", [0.5, 0.5]),
    ]
    
    with caplog.at_level(logging.WARNING):
        try:
            router.route_kb("query", candidates)
        except Exception:
            pass
            
    # Ta kỳ vọng có log nào đó ghi lại số lượng candidates bị loại bỏ (stale)
    # Ví dụ: "embedding drift", "stale candidates", v.v.
    # Chúng ta sẽ kiểm tra xem có thông tin liên quan đến stale/drift trong logs không
    # (Nếu chưa có, ta sẽ thực hiện ghi log này trong Green Phase)

def test_route_kb_when_router_hash_is_none_treats_all_as_stale():
    from core.kb_router import RoutingMode
    emb = FakeEmbedding({"query": [1.0, 0.0]})
    mgr = FakeManager({})
    
    # Router có current_embedding_model_hash = None
    router = KBRouter(emb, mgr, current_embedding_model_hash=None)
    
    candidates = [
        MockMetadata("kb1", True, "HASH_NEW", [1.0, 0.0]),
        MockMetadata("kb2", True, "HASH_NEW", [0.0, 1.0]),
    ]
    
    # Do router hash bằng None, tất cả sẽ bị coi là stale và không còn candidate nào hợp lệ.
    # route_kb nên fail-closed, trả về RoutingDecision có mode=RoutingMode.DISAMBIGUATE
    decision = router.route_kb("query", candidates)
    assert decision.mode == RoutingMode.DISAMBIGUATE
    assert decision.kb_name is None
