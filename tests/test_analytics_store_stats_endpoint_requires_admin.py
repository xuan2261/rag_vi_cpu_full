import pytest

def test_stats_endpoint_requires_admin(client_with_routers, admin_token):
    # Ensure clean state without authorization header
    if "Authorization" in client_with_routers.headers:
        del client_with_routers.headers["Authorization"]
        
    # 1. Access without admin token -> should raise 401 Unauthorized
    resp = client_with_routers.get("/api/v1/analytics/stats")
    assert resp.status_code in (401, 403)
    
    # 2. Access with admin token -> should succeed 200
    client_with_routers.headers["Authorization"] = f"Bearer {admin_token}"
    resp_auth = client_with_routers.get("/api/v1/analytics/stats")
    assert resp_auth.status_code == 200
    
    data = resp_auth.json()
    assert data["success"] is True
    assert "buffer_size" in data["data"]
    assert "dropped" in data["data"]
    
    # 3. Check public overview does NOT leak counter
    # Remove authorization to test public access
    if "Authorization" in client_with_routers.headers:
        del client_with_routers.headers["Authorization"]
        
    resp_public = client_with_routers.get("/api/analytics/overview")
    assert resp_public.status_code == 200
    public_data = resp_public.json()
    
    stats_obj = public_data
    if "data" in public_data:
        stats_obj = public_data["data"]
        
    assert "buffer_size" not in stats_obj
    assert "dropped" not in stats_obj
    if "stats" in stats_obj:
        assert "buffer_size" not in stats_obj["stats"]
        assert "dropped" not in stats_obj["stats"]
