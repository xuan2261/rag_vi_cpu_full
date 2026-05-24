"""
Concurrency smoke test to verify that SSE slots do not leak under high mixed load.
"""

import asyncio
import os
import pytest
import httpx
from fastapi import FastAPI
from core.config_values import get_config
from core.app_factory import create_app, register_routers
from routes.state import get_app_state
from core.conversation_memory import get_conversation_manager, reset_conversation_manager
from core.shared_store import init_schema
from core import sse_concurrency


@pytest.fixture
def smoke_app(tmp_path, admin_token, monkeypatch, mock_embedding):
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))
    monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "20")  # Set capacity to 20 for concurrent stress test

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

    # Mock components to run instantly and avoid heavy computations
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

    sse_concurrency._reset()

    # Bypass rate limit during concurrency test to prevent HTTP 503 from throttling slots release tests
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

    yield app

    reset_conversation_manager()
    sse_concurrency._reset()


@pytest.mark.anyio
async def test_concurrent_ask_stream_no_slot_leak_mixed_load(smoke_app):
    """Fire 100 concurrent stream requests (50 valid, 50 invalid) and assert no slot leakage."""
    transport = httpx.ASGITransport(app=smoke_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=15) as client:
        tasks = []
        # We fire 50 valid and 50 invalid streams to simulate mixed traffic
        for i in range(50):
            # Valid question
            tasks.append(client.post("/ask/stream", json={"question": f"normal query {i}", "kb": "default"}))
            # Invalid kb or super long question triggering validation error
            tasks.append(client.post("/ask/stream", json={"question": "x" * 50000, "kb": "<bogus>"}))

        # Run concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)

    # Allow some time for background tasks to clean up
    await asyncio.sleep(0.5)

    # Assert that all active slots have been released properly
    assert sse_concurrency._active == 0, f"SSE slots leaked: {sse_concurrency._active} slots still held active"
