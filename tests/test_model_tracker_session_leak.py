from __future__ import annotations

import time
import asyncio
import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from core.config_values import get_config
from core.app_factory import create_app, register_routers
from routes.state import get_app_state
from core.conversation_memory import get_conversation_manager, reset_conversation_manager
from core.shared_store import init_schema
from core.model_performance_tracker import model_tracker


@pytest.fixture
def mock_disconnect_client(tmp_path, admin_token, monkeypatch, mock_embedding):
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))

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

    class FakeLLM:
        def create_chat_completion(self, **kwargs):
            def chunk_generator():
                for i in range(10):
                    time.sleep(0.1)
                    yield {
                        "choices": [
                            {
                                "delta": {"content": f"chunk {i} "},
                                "finish_reason": None
                            }
                        ]
                    }
            return chunk_generator()

    state.set_rag_logger(MockLogger())
    state.set_rag_debugger(MockDebugger())
    state.set_normalize_text(lambda x: x)
    state.set_clean_response_text(lambda x, **kw: x)
    state.set_nice_title(lambda x: x)
    state.set_try_canonical_answer(lambda *args, **kwargs: None)
    
    state.set_llm_loader(lambda *args, **kwargs: FakeLLM())
    state.set_emb_loader(lambda *args, **kwargs: mock_embedding)
    
    state.set_model_tracker(model_tracker)
    model_tracker.active_sessions.clear()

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
    model_tracker.active_sessions.clear()


def test_model_tracker_session_ended_on_client_disconnect(mock_disconnect_client, monkeypatch):
    """Client ngắt kết nối giữa chừng phải kết thúc và giải phóng các session trong model_tracker."""
    state = get_app_state()
    tracker = state.model_tracker
    
    # Theo dõi các session ID sinh ra trong chính test case này để tránh race condition song song
    created_sessions = []
    original_start_session = tracker.start_session
    
    def mock_start_session(model_id, session_type, context=None):
        sid = original_start_session(model_id, session_type, context)
        created_sessions.append(sid)
        return sid
        
    monkeypatch.setattr(tracker, "start_session", mock_start_session)
    
    # Mock is_disconnected của Request
    call_count = [0]
    async def mock_is_disconnected():
        call_count[0] += 1
        if call_count[0] >= 3:
            return True
        return False

    monkeypatch.setattr(Request, "is_disconnected", mock_is_disconnected)
    
    # Gửi request stream
    resp = mock_disconnect_client.post("/ask/stream", json={"question": "test", "kb": "default"})
    assert resp.status_code == 200
    
    # Tiêu thụ stream để kích hoạt generator chạy và chạm tới mock disconnect
    try:
        for chunk in resp.iter_lines():
            pass
    except Exception:
        pass
    
    # Đợi tối đa 15.0 giây để event loop thực hiện dọn dẹp các session của chính test này
    start_wait = time.time()
    while time.time() - start_wait < 15.0:
        if not any(sid in tracker.active_sessions for sid in created_sessions):
            break
        time.sleep(0.05)


    # Khẳng định hai session cụ thể này đã được giải phóng hoàn toàn sạch sẽ
    for sid in created_sessions:
        assert sid not in tracker.active_sessions
