import pytest
from unittest.mock import Mock, patch
from routes.state import AppState, get_app_state, rebuild_kb_routing_components

def test_recompute_stale_descriptors_after_model_swap():
    # Test that model swap triggers recompute stale descriptors via the shared executor
    from core.kb_manager import KBManager
    
    mock_mgr = Mock(spec=KBManager)
    mock_mgr.list_kbs.return_value = ["kb1", "kb2", "kb3"]
    
    # We will test the wiring: rebuild_kb_routing_components should submit recompute_stale_descriptors to the executor
    state = get_app_state()
    state.set_kb_manager(mock_mgr)
    
    # Mock executor
    mock_executor = Mock()
    state.kb_descriptor_executor = mock_executor
    
    with patch("core.kb_descriptor.DescriptorBuilder.compute_embedding_model_hash", return_value="NEW_HASH"):
        with patch.object(state, "get_emb", return_value=Mock()):
            rebuild_kb_routing_components(state, "some_path")
            
    # Check that recompute_stale_descriptors was submitted
    mock_executor.submit.assert_called_with(mock_mgr.recompute_stale_descriptors, "NEW_HASH")

def test_recompute_stale_uses_bounded_executor():
    # Test that AppState initializes kb_descriptor_executor as a bounded ThreadPoolExecutor
    state = AppState()
    # It should have max_workers=2
    assert state.kb_descriptor_executor is not None
    # We can check the max_workers attribute of ThreadPoolExecutor (which is _max_workers in Python stdlib)
    assert state.kb_descriptor_executor._max_workers == 2

def test_descriptor_status_endpoint_admin_only(client_with_routers, auth_client_with_routers, admin_token):
    # Test that anon GET /kbs/descriptor-status is rejected (401/403) and admin GET is accepted (200)
    # Ensure client has no Authorization header for anonymous request
    if "Authorization" in client_with_routers.headers:
        del client_with_routers.headers["Authorization"]
        
    resp = client_with_routers.get("/kbs/descriptor-status")
    assert resp.status_code in (401, 403)
    
    # Mock descriptor_status return using a simple explicit mock class to avoid Mock serialization recursion
    class SimpleKBManagerMock:
        def descriptor_status(self):
            return [
                {"kb_name": "kb1", "has_descriptor": True, "hash_matches_current": True, "last_recompute_at": "2026-05-18"}
            ]
            
    mock_mgr = SimpleKBManagerMock()
    
    state = get_app_state()
    old_mgr = state.kb_manager
    state.set_kb_manager(mock_mgr)
    try:
        # Re-apply header for admin request
        auth_client_with_routers.headers.update({"Authorization": f"Bearer {admin_token}"})
        resp = auth_client_with_routers.get("/kbs/descriptor-status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert len(data["status"]) == 1
        assert data["status"][0]["kb_name"] == "kb1"
    finally:
        state.set_kb_manager(old_mgr)
