"""
Smoke test to verify that the event loop remains highly responsive to health checks
even under heavy simulated streaming load.
"""

import asyncio
import time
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
    monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "30")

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

    # Mock _do_retrieval to be synchronous and slow (2 seconds)
    # Since Phase 01 wraps this in asyncio.to_thread, it should execute in a separate thread pool
    # and NOT block the main event loop, letting health checks complete immediately.
    def slow_retrieval(*args, **kwargs):
        time.sleep(2.0)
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
        slow_retrieval
    )

    yield app

    reset_conversation_manager()
    sse_concurrency._reset()


@pytest.mark.anyio
async def test_event_loop_responsive_during_heavy_load(smoke_app):
    """Simulate heavy CPU-bound retrieval tasks on threadpool, and check if health endpoint remains responsive."""
    transport = httpx.ASGITransport(app=smoke_app)
    
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30) as client:
        # 1. Fire 15 concurrent slow queries in background tasks
        slow_tasks = []
        for i in range(15):
            coro = client.post("/ask/stream", json={"question": f"slow query {i}", "kb": "default"})
            slow_tasks.append(asyncio.create_task(coro))

        # Wait a small fraction to let tasks start and enter slow_retrieval
        await asyncio.sleep(0.2)

        # 2. Fire 30 sequential health checks to test event loop latency
        health_latencies = []
        for _ in range(30):
            start = time.perf_counter()
            resp = await client.get("/api/v1/health/live")
            latency = time.perf_counter() - start
            assert resp.status_code == 200
            health_latencies.append(latency)
            await asyncio.sleep(0.05)

        # Clean up background tasks
        await asyncio.gather(*slow_tasks, return_exceptions=True)

    # Log latencies for visibility
    print(f"\nHealth Check Latencies: min={min(health_latencies):.4f}s, max={max(health_latencies):.4f}s, avg={sum(health_latencies)/len(health_latencies):.4f}s")
    
    # Assert event loop responsiveness
    # The event loop should NOT block for 2 seconds. Average latency must be < 150ms and max < 500ms on local machine.
    avg_latency = sum(health_latencies) / len(health_latencies)
    assert avg_latency < 0.150, f"Event loop stalled: average health check latency too high ({avg_latency:.4f}s)"
    assert max(health_latencies) < 0.500, f"Event loop stalled: maximum health check latency too high ({max(health_latencies):.4f}s)"
