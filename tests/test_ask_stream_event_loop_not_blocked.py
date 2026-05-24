from __future__ import annotations

import time
import asyncio
import pytest
from fastapi.testclient import TestClient
from core.config_values import get_config
from core.app_factory import create_app, register_routers
from routes.state import get_app_state
from core.conversation_memory import get_conversation_manager, reset_conversation_manager
from core.shared_store import init_schema


@pytest.fixture
def mock_health_client(tmp_path, admin_token, monkeypatch, mock_embedding):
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

    # Bypass rate limit trong tests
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

    yield TestClient(app, raise_server_exceptions=False)
    
    reset_conversation_manager()


def test_health_endpoint_responsive_during_ask_stream(mock_health_client, monkeypatch):
    """Event loop không bị chặn trong quá trình làm retrieval chậm (phải phản hồi health check nhanh)."""
    
    # Giả lập _do_retrieval chạy cực kỳ chậm (sleep 1.0 giây đồng bộ)
    def slow_do_retrieval(*args, **kwargs):
        time.sleep(1.0)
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

    monkeypatch.setattr("routes.ask._do_retrieval", slow_do_retrieval)

    # Dùng một thread pool hoặc loop để gọi song song stream và health check
    # Vì TestClient đồng bộ, để kiểm tra tính responsive thực tế trong môi trường async
    # chúng ta có thể gọi thông qua event loop với run_in_executor hoặc chạy trong thread.
    import threading
    
    health_response_times = []
    
    def trigger_stream():
        # Gọi /ask/stream sẽ block thread này vì client chạy sync,
        # nhưng nếu FastAPI event loop không bị block, thread khác gọi health check vẫn được xử lý async ngay.
        mock_health_client.post("/ask/stream", json={"question": "test", "kb": "default"})

    def trigger_health():
        # Chờ 200ms để đảm bảo stream đã bắt đầu và đang sleep trong _do_retrieval
        time.sleep(0.2)
        start_time = time.perf_counter()
        resp = mock_health_client.get("/api/v1/health/live")
        end_time = time.perf_counter()
        health_response_times.append((resp.status_code, end_time - start_time))

    t1 = threading.Thread(target=trigger_stream)
    t2 = threading.Thread(target=trigger_health)
    
    t1.start()
    t2.start()
    
    t1.join()
    t2.join()
    
    assert len(health_response_times) == 1
    status, duration = health_response_times[0]
    assert status == 200
    # Nếu event loop bị block bởi time.sleep(1.0), health check sẽ mất ít nhất ~0.8s
    # Nếu event loop chạy trơn tru trong thread khác của uvicorn (hoặc do to_thread giải phóng GIL), duration < 0.15s (150ms)
    assert duration < 0.25, f"Health check took too long: {duration:.3f}s (Event loop blocked!)"
