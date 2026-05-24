from __future__ import annotations

import time
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.base import BaseHTTPMiddleware

from core.config_values import get_config
from core.app_factory import create_app, register_routers
from routes.state import get_app_state
from core.conversation_memory import get_conversation_manager, reset_conversation_manager
from core.shared_store import init_schema


class MockClientIPMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            headers = dict(scope.get("headers", []))
            if b"x-mock-ip" in headers:
                mock_ip = headers[b"x-mock-ip"].decode("utf-8")
                scope["client"] = (mock_ip, 50000)
            elif b"x-mock-ip-none" in headers:
                if "client" in scope:
                    scope["client"] = None
        await self.app(scope, receive, send)


@pytest.fixture
def mock_ip_client(tmp_path, admin_token, monkeypatch, mock_embedding):
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))

    # Reset config & state
    get_config().reset()
    reset_conversation_manager()
    
    app = create_app(test_mode=True)
    register_routers(app, data_dir=tmp_path / "data")
    
    app.add_middleware(MockClientIPMiddleware)
    
    db_path = tmp_path / "data" / "shared_state.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    init_schema(db_path)
    
    state = get_app_state()
    mgr = get_conversation_manager(db_path=str(db_path))
    state.set_conversation_manager(mgr)
    
    # Mock loggers and debuggers to prevent crash in non-blocked request paths
    class MockLogger:
        def info(self, *args, **kwargs): pass
        def start_timer(self, *args, **kwargs): pass
        def end_timer(self, *args, **kwargs): return 1.0
        def track_metric(self, *args, **kwargs): pass
        def llm_generation(self, *args, **kwargs): pass
        def error(self, *args, **kwargs): pass
        def warning(self, *args, **kwargs): pass
        def step_debugging(self, *args, **kwargs): pass
        def get_system_info(self, *args, **kwargs): return {"os": "windows", "cpu": "mock"}
        
    class MockDebugger:
        def start_session(self, *args, **kwargs): return "debug_session_1"
        def breakpoint(self, *args, **kwargs): pass
        def end_session(self, *args, **kwargs): return None
        
    class MockTracker:
        def register_model(self, *args, **kwargs): return "model_1"
        def start_session(self, *args, **kwargs): return "session_1"
        def end_session(self, *args, **kwargs): pass

    class FakeLLM:
        def create_chat_completion(self, **kwargs):
            return {
                "choices": [
                    {
                        "message": {
                            "content": "Đây là câu trả lời mẫu cho test [1]."
                        }
                    }
                ],
                "usage": {"total_tokens": 10}
            }

    state.set_rag_logger(MockLogger())
    state.set_rag_debugger(MockDebugger())
    state.set_model_tracker(MockTracker())
    state.set_normalize_text(lambda x: x)
    state.set_clean_response_text(lambda x, **kw: x)
    state.set_nice_title(lambda x: x)
    state.set_try_canonical_answer(lambda *args, **kwargs: None)
    
    # Mock model loaders
    state.set_llm_loader(lambda *args, **kwargs: FakeLLM())
    state.set_emb_loader(lambda *args, **kwargs: mock_embedding)
    
    # Mock _do_retrieval to avoid needing a real index
    monkeypatch.setattr(
        "routes.ask._do_retrieval",
        lambda *args, **kwargs: (
            "q",
            None,
            [{"text": "Sample text", "meta": {"source": "src.txt", "article": "Điều 1"}}],
            None,
            [{"text": "Sample text", "meta": {"source": "src.txt", "article": "Điều 1"}}],
            "Sample text",
            0.1,
            0.1,
            {}
        )
    )

    # Thiết lập rate limit window là 5.0s
    get_config().RATE_LIMIT_ASK_WINDOW_SEC = 5.0
    
    yield TestClient(app, raise_server_exceptions=False)
    
    # Dọn dẹp sau test
    reset_conversation_manager()


def test_per_ip_rate_limit_blocks_burst(mock_ip_client):
    """Gửi 6 requests liên tục từ cùng 1 IP -> cái đầu tiên thành công, các cái sau bị 503."""
    headers_ip1 = {"x-mock-ip": "1.2.3.4"}
    
    # Request 1: OK
    resp1 = mock_ip_client.post("/ask", json={"question": "Xin chào RAG"}, headers=headers_ip1)
    assert resp1.status_code == 200, f"Expected 200, got {resp1.status_code}: {resp1.text}"
    
    # Các request tiếp theo trong window 5s từ cùng IP1: bị 503
    for i in range(5):
        resp = mock_ip_client.post("/ask", json={"question": "Xin chào RAG"}, headers=headers_ip1)
        assert resp.status_code == 503, f"Req {i+2} should be rate limited to 503, got {resp.status_code}"
        assert resp.json()["error"]["code"] == "INTERNAL_ERROR"


def test_per_ip_rate_limit_distinct_ips_independent(mock_ip_client):
    """Các IP khác nhau hoạt động độc lập và không chặn nhau."""
    # IP1 gửi request -> thành công
    resp_ip1 = mock_ip_client.post("/ask", json={"question": "IP1"}, headers={"x-mock-ip": "1.1.1.1"})
    assert resp_ip1.status_code == 200
    
    # IP2 gửi request -> cũng thành công
    resp_ip2 = mock_ip_client.post("/ask", json={"question": "IP2"}, headers={"x-mock-ip": "2.2.2.2"})
    assert resp_ip2.status_code == 200
    
    # IP1 gửi lại trong window -> bị chặn
    resp_ip1_again = mock_ip_client.post("/ask", json={"question": "IP1"}, headers={"x-mock-ip": "1.1.1.1"})
    assert resp_ip1_again.status_code == 503


def test_per_ip_rate_limit_handles_missing_client(mock_ip_client):
    """Trường hợp client IP bị thiếu (client = None) thì gán mặc định là 'unknown'."""
    # Gửi request với mock-ip-none để scope['client'] = None
    resp1 = mock_ip_client.post("/ask", json={"question": "No client IP"}, headers={"x-mock-ip-none": "true"})
    assert resp1.status_code == 200
    
    # Request tiếp theo không có IP -> bị 503
    resp2 = mock_ip_client.post("/ask", json={"question": "No client IP again"}, headers={"x-mock-ip-none": "true"})
    assert resp2.status_code == 503
