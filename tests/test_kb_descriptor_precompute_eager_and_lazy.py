import os
import time
import pytest
import concurrent.futures
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from routes.state import AppState, get_app_state

def test_kb_descriptor_lazy_fallback_persists_with_current_hash():
    # Test that lazy descriptor fallback persists with the current embedding model hash
    from core.kb_router import KBRouter
    
    mock_emb = Mock()
    mock_emb.encode.return_value = [0.1, 0.2]
    
    mock_mgr = Mock()
    mock_mgr.get_descriptor.return_value = {
        "go_live": True,
        "embedding_model_hash": "SOME_HASH",
        "descriptor_vector": None,
    }
    mock_mgr.get_kb_info.return_value = {
        "metadata": {
            "name": "kb_a",
            "display_name": "KB A",
            "description": "Desc A",
            "created_at": "2026-05-18",
            "updated_at": "2026-05-18",
            "embedding_model_name": "emb",
            "embedding_model_path": "path",
            "embedding_model_hash": "CURRENT_HASH",
            "embedding_dimension": 2,
            "total_documents": 0,
            "total_chunks": 0,
            "total_size_bytes": 0,
        }
    }
    mock_mgr.list_kbs.return_value = ["kb_a"]
    
    router = KBRouter(
        mock_emb,
        mock_mgr,
        current_embedding_model_hash="CURRENT_HASH"
    )
    # Mock staleness to be False for CURRENT_HASH but True for others
    router._is_stale_hash = Mock(return_value=False)
    
    vec = router._ensure_descriptor_vector("kb_a", 2)
    
    assert vec is not None
    mock_emb.encode.assert_called_once()
    mock_mgr.set_descriptor_vector.assert_called_once()
    # Check that current_embedding_model_hash was passed to set_descriptor_vector
    args, kwargs = mock_mgr.set_descriptor_vector.call_args
    assert kwargs.get("hash") == "CURRENT_HASH"

def test_kb_descriptor_set_vector_rejected_when_go_live_reverted_during_encode(tmp_path):
    # TOCTOU: test that set_descriptor_vector is rejected if go_live is reverted to False during encode
    from core.kb_pkg.manager_core import KBManagerBase
    from core.kb_pkg.descriptor_crud import KBDescriptorCrudMixin
    from core.kb_pkg.crud import KBCrudMixin
    
    class TestKBManager(KBCrudMixin, KBDescriptorCrudMixin, KBManagerBase):
        pass
        
    mgr = TestKBManager(tmp_path, tmp_path, tmp_path)
    mgr.create_kb("kb_test", "KB Test", "Test description")
    
    # Needs at least 8 queries to go live
    mgr.set_sample_queries_and_go_live("kb_test", [f"q{i}" for i in range(8)], True)
    assert mgr.get_descriptor("kb_test")["go_live"] is True
    
    # Revert go_live to False
    mgr.set_go_live("kb_test", False)
    assert mgr.get_descriptor("kb_test")["go_live"] is False
    
    # Calling set_descriptor_vector with expected_go_live=True should be rejected
    ok = mgr.set_descriptor_vector("kb_test", [0.1, 0.2], expected_go_live=True)
    assert ok is False
    assert mgr.get_descriptor("kb_test")["descriptor_vector"] is None

def test_eager_precompute_on_go_live_transition(auth_client_with_routers, tmp_path):
    # Test POST /kbs/{kb_name}/go-live triggers precompute and sets go_live=True
    from routes.state import get_app_state
    
    state = get_app_state()
    old_mgr = state.kb_manager
    
    from core.kb_pkg.manager_core import KBManagerBase
    from core.kb_pkg.descriptor_crud import KBDescriptorCrudMixin
    from core.kb_pkg.crud import KBCrudMixin
    
    class TestKBManager(KBCrudMixin, KBDescriptorCrudMixin, KBManagerBase):
        pass
        
    mgr = TestKBManager(tmp_path, tmp_path, tmp_path)
    state.set_kb_manager(mgr)
    
    mock_emb = Mock()
    mock_emb.encode.return_value = [0.1, 0.2]
    old_emb_loader = state._emb_loader
    state._emb_loader = lambda path: mock_emb
    
    try:
        mgr.create_kb("kb_eager", "KB Eager", "Test description")
        
        # Add sample queries but keep go_live=False originally (minimum 8 queries)
        mgr.set_sample_queries_and_go_live("kb_eager", [f"q{i}" for i in range(8)], False)
        assert mgr.get_descriptor("kb_eager")["go_live"] is False
        
        resp = auth_client_with_routers.post("/kbs/kb_eager/go-live")
        assert resp.status_code == 202
        data = resp.json()
        assert data["ok"] is True
        assert "status_url" in data
        
        status_url = data["status_url"]
        status_data = {}
        for _ in range(50):
            status_resp = auth_client_with_routers.get(status_url)
            assert status_resp.status_code == 200
            status_data = status_resp.json()
            if status_data["state"] in ("done", "failed"):
                break
            time.sleep(0.02)
            
        assert status_data["state"] == "done"
        
        desc = mgr.get_descriptor("kb_eager")
        assert desc["go_live"] is True
        assert desc["descriptor_vector"] == [0.1, 0.2]
        
    finally:
        state.set_kb_manager(old_mgr)
        state._emb_loader = old_emb_loader

def test_precompute_failure_does_not_block_go_live(auth_client_with_routers, tmp_path):
    # Test that precompute failure does not block go-live
    from routes.state import get_app_state
    
    state = get_app_state()
    old_mgr = state.kb_manager
    
    from core.kb_pkg.manager_core import KBManagerBase
    from core.kb_pkg.descriptor_crud import KBDescriptorCrudMixin
    from core.kb_pkg.crud import KBCrudMixin
    
    class TestKBManager(KBCrudMixin, KBDescriptorCrudMixin, KBManagerBase):
        pass
        
    mgr = TestKBManager(tmp_path, tmp_path, tmp_path)
    state.set_kb_manager(mgr)
    
    mock_emb = Mock()
    mock_emb.encode.side_effect = ValueError("simulated encode failure")
    old_emb_loader = state._emb_loader
    state._emb_loader = lambda path: mock_emb
    
    try:
        mgr.create_kb("kb_fail", "KB Fail", "Test description")
        mgr.set_sample_queries_and_go_live("kb_fail", [f"q{i}" for i in range(8)], False)
        
        resp = auth_client_with_routers.post("/kbs/kb_fail/go-live")
        assert resp.status_code == 202
        data = resp.json()
        
        status_url = data["status_url"]
        status_data = {}
        for _ in range(50):
            status_resp = auth_client_with_routers.get(status_url)
            status_data = status_resp.json()
            if status_data["state"] in ("done", "failed"):
                break
            time.sleep(0.02)
            
        assert status_data["state"] == "failed"
        assert status_data["error"] == "RuntimeError"
        
        desc = mgr.get_descriptor("kb_fail")
        assert desc["go_live"] is True
        assert desc["descriptor_vector"] is None
        
    finally:
        state.set_kb_manager(old_mgr)
        state._emb_loader = old_emb_loader
