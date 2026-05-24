"""Phase 4 - TDD Step 5: Fail-closed when all candidates are stale."""
from __future__ import annotations

import pytest
from core.kb_router import KBRouter, RoutingMode
from tests.test_kb_router import FakeEmbedding, FakeManager

class MockMetadata:
    def __init__(self, name: str, go_live: bool, embedding_model_hash: str, descriptor_vector: list):
        self.name = name
        self.go_live = go_live
        self.embedding_model_hash = embedding_model_hash
        self.descriptor_vector = descriptor_vector

def test_returns_disambiguate_when_pool_empty_after_drift_filter():
    emb = FakeEmbedding({"query": [1.0, 0.0]})
    mgr = FakeManager({})
    
    # Router có current_embedding_model_hash = "HASH_NEW"
    router = KBRouter(emb, mgr, current_embedding_model_hash="HASH_NEW")
    
    # Candidates đều có HASH_OLD
    candidates = [
        MockMetadata("kb1", True, "HASH_OLD", [1.0, 0.0]),
        MockMetadata("kb2", True, "HASH_OLD", [0.0, 1.0]),
        MockMetadata("kb3", True, "HASH_OLD", [0.5, 0.5]),
    ]
    
    # route_kb nên fail-closed, trả về RoutingDecision có mode=RoutingMode.DISAMBIGUATE
    decision = router.route_kb("query", candidates)
    
    assert decision.mode == RoutingMode.DISAMBIGUATE
    assert decision.kb_name is None
