"""
Attack rerun test: Verify that multiple bad streaming requests which raise exceptions internally
do NOT cause permanent SSE slot exhaustion. The 5th legitimate request must succeed.
"""

import pytest
from fastapi.testclient import TestClient
from core.config_values import get_config
from core.app_factory import create_app, register_routers
from routes.state import get_app_state
from core.conversation_memory import get_conversation_manager, reset_conversation_manager
from core.shared_store import init_schema
from core import sse_concurrency


@pytest.fixture
def attack_client(tmp_path, admin_token, monkeypatch, mock_embedding):
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))
    monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "4")  # Giới hạn slot là 4 để dễ test

    get_config().reset()
    reset_conversation_manager()

    app = create_app(test_mode=True)
    register_routers(app, data_dir=tmp_path / "data")

    db_path = tmp_path / "data" / "shared_state.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    init_schema(db_path)

    state = get_app_state()
    mgr = get_conversation_manager(db_path=str(db_path))
    state.set_conversation_manager(mgr)

    # Mock loggers and debuggers to prevent crash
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
        def register_model(self, *args, **kwargs): return "model"
        def start_session(self, *args, **kwargs): return "session"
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

    sse_concurrency._reset()

    # Bypass rate limit during slot leak tests
    monkeypatch.setattr(
        "routes.ask.try_acquire_rate_limit",
        lambda *args, **kwargs: True
    )

    class MockAutoKB:
        early_response = None
        resolved_kb = "default"

    monkeypatch.setattr(
        "routes.ask.maybe_resolve_auto_kb",
        lambda *args, **kwargs: MockAutoKB()
    )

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

    yield TestClient(app, raise_server_exceptions=False)

    reset_conversation_manager()
    sse_concurrency._reset()


def test_4_bad_stream_requests_do_not_exhaust_slots(attack_client, monkeypatch):
    """Raise exceptions on first 4 stream calls. The 5th call (legitimate) should still succeed."""
    state = get_app_state()

    # Setup failing retrieval on the first 4 calls
    call_count = 0

    def potentially_failing_retrieval(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count <= 4:
            raise RuntimeError(f"Simulated retrieval failure {call_count}")
        return (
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

    monkeypatch.setattr(
        "routes.ask._do_retrieval",
        potentially_failing_retrieval
    )

    # Send 4 requests that raise exceptions
    for i in range(4):
        resp = attack_client.post("/ask/stream", json={"question": f"bad query {i}", "kb": "default"})
        assert resp.status_code == 500, f"Expected 500, got {resp.status_code}"

    # Verify that we can still send the 5th legitimate request and get 200 (since SSE capacity is 4, if slots leaked, it would fail with 503)
    resp_ok = attack_client.post("/ask/stream", json={"question": "good query", "kb": "default"})
    assert resp_ok.status_code == 200, f"Expected 200 on 5th call, got {resp_ok.status_code}: {resp_ok.text}"
    assert len(resp_ok.text) > 0
