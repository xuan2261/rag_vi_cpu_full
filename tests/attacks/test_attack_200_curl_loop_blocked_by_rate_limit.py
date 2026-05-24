"""
Attack rerun test: Verify that a burst of 200 sequential requests from the same IP
is blocked by the rate limiter (returning 503), while other IPs are still served successfully.
"""

import pytest
from fastapi.testclient import TestClient
from core.config_values import get_config
from core.app_factory import create_app, register_routers
from routes.state import get_app_state
from core.conversation_memory import get_conversation_manager, reset_conversation_manager
from core.shared_store import init_schema


class MockClientIPMiddleware:
    """FastAPI Middleware to mock requests' client IP using HTTP headers."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") in ("http", "websocket"):
            headers = dict(scope.get("headers", []))
            if b"x-mock-ip" in headers:
                mock_ip = headers[b"x-mock-ip"].decode("utf-8")
                scope["client"] = (mock_ip, 50000)
        await self.app(scope, receive, send)


@pytest.fixture
def attack_client(tmp_path, admin_token, monkeypatch, mock_embedding):
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))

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

    # Mock components to run instantly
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
        def start_session(self, *args, **kwargs): return "debug_session"
        def breakpoint(self, *args, **kwargs): pass
        def end_session(self, *args, **kwargs): return None

    class MockTracker:
        def register_model(self, *args, **kwargs): return "model_1"
        def start_session(self, *args, **kwargs): return "session_1"
        def end_session(self, *args, **kwargs): pass

    class FakeLLM:
        def create_chat_completion(self, **kwargs):
            return {
                "choices": [{"message": {"content": "Đây là câu trả lời mẫu cho test."}}],
                "usage": {"total_tokens": 10}
            }

    state.set_rag_logger(MockLogger())
    state.set_rag_debugger(MockDebugger())
    state.set_model_tracker(MockTracker())
    state.set_normalize_text(lambda x: x)
    state.set_clean_response_text(lambda x, **kw: x)
    state.set_nice_title(lambda x: x)
    state.set_try_canonical_answer(lambda *args, **kwargs: None)

    state.set_llm_loader(lambda *args, **kwargs: FakeLLM())
    state.set_emb_loader(lambda *args, **kwargs: mock_embedding)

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

    get_config().RATE_LIMIT_ASK_WINDOW_SEC = 10.0  # Set window high for the rate limit test

    yield TestClient(app, raise_server_exceptions=False)

    reset_conversation_manager()


def test_200_curl_loop_rate_limit(attack_client):
    """200 sequential calls from same IP mock. 1st passes, remaining 199 are blocked, other IPs still pass."""
    headers_ip_a = {"x-mock-ip": "192.168.1.100"}
    headers_ip_b = {"x-mock-ip": "192.168.1.200"}

    # First call from IP A should succeed
    resp_first = attack_client.post("/ask", json={"question": "Câu hỏi đầu tiên"}, headers=headers_ip_a)
    assert resp_first.status_code == 200, f"Expected 200, got {resp_first.status_code}: {resp_first.text}"

    # Remaining 199 calls from IP A must be rate-limited (503)
    blocked_count = 0
    for _ in range(199):
        resp = attack_client.post("/ask", json={"question": "Câu hỏi lặp"}, headers=headers_ip_a)
        if resp.status_code == 503:
            blocked_count += 1

    assert blocked_count == 199, f"Expected all 199 sequential calls to be blocked, but only {blocked_count} were."

    # Call from IP B must succeed independently
    resp_ip_b = attack_client.post("/ask", json={"question": "Câu hỏi từ IP B"}, headers=headers_ip_b)
    assert resp_ip_b.status_code == 200, f"Expected 200 for distinct IP B, got {resp_ip_b.status_code}"
