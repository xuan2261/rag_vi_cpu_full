from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient
from core.config_values import get_config
from core.app_factory import create_app, register_routers
from routes.state import get_app_state
from core.conversation_memory import get_conversation_manager, reset_conversation_manager
from core.shared_store import init_schema
from core.sse_concurrency import acquire_sse_slot, release_sse_slot, _reset, get_sse_capacity


@pytest.fixture
def mock_sse_client(tmp_path, admin_token, monkeypatch, mock_embedding):
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))
    monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "2")  # Giới hạn slot là 2 để dễ test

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
    
    # Mock loggers and debuggers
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
                "choices": [{"message": {"content": "Đây là câu trả lời streaming mẫu"}}],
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
    
    # Reset SSE module
    from core import sse_concurrency
    sse_concurrency._reset()

    # Bypass rate limit trong tests sse slot leak
    monkeypatch.setattr(
        "routes.ask.try_acquire_rate_limit",
        lambda *args, **kwargs: True
    )

    # Mặc định bypass chitchat gate và đi thẳng vào luồng chính
    class MockAutoKB:
        early_response = None
        resolved_kb = "default"
    
    monkeypatch.setattr(
        "routes.ask.maybe_resolve_auto_kb",
        lambda *args, **kwargs: MockAutoKB()
    )

    # Mock _do_retrieval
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


def test_slot_released_when_auto_kb_resolution_raises(mock_sse_client, monkeypatch):
    """Ngoại lệ trong maybe_resolve_auto_kb (kb='auto') không gây rò rỉ slot SSE."""
    # Patch maybe_resolve_auto_kb để ném lỗi
    monkeypatch.setattr(
        "routes.ask.maybe_resolve_auto_kb",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("Mock auto-kb error"))
    )
    
    # Gửi 5 requests -> tất cả đều thất bại (lỗi 500)
    for i in range(5):
        resp = mock_sse_client.post("/ask/stream", json={"question": "test", "kb": "auto"})
        assert resp.status_code == 500
        
    # Vì slot được giải phóng chính xác, chúng ta vẫn acquire được slot thứ 6 thủ công
    from core import sse_concurrency
    assert sse_concurrency.acquire_sse_slot() is True


def test_slot_released_on_get_emb_failure(mock_sse_client, monkeypatch):
    """Ngoại lệ khi lấy embedding model không gây rò rỉ slot SSE."""
    state = get_app_state()
    # Patch state.get_emb để ném lỗi
    monkeypatch.setattr(
        state,
        "get_emb",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("Mock emb loading error"))
    )
    
    for i in range(5):
        resp = mock_sse_client.post("/ask/stream", json={"question": "test", "kb": "default"})
        assert resp.status_code == 500
        
    from core import sse_concurrency
    assert sse_concurrency.acquire_sse_slot() is True


def test_slot_released_on_normal_streaming_completion(mock_sse_client):
    """Luồng bình thường hoàn tất thành công sẽ giải phóng slot SSE qua BackgroundTask."""
    # SSE_CONCURRENCY_LIMIT là 2
    # Gửi request thành công -> TestClient tự động consume hết stream và kích hoạt background task
    resp = mock_sse_client.post("/ask/stream", json={"question": "test", "kb": "default"})
    assert resp.status_code == 200
    assert len(resp.text) > 0
    
    # Vì BackgroundTask đã giải phóng slot, chúng ta vẫn acquire được cả 2 slot
    from core import sse_concurrency
    assert sse_concurrency.acquire_sse_slot() is True
    assert sse_concurrency.acquire_sse_slot() is True
    assert sse_concurrency.acquire_sse_slot() is False  # Slot thứ 3 bị chặn
