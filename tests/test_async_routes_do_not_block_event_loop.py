import pytest
import time
import asyncio
import httpx
import core.rate_limit
from core.app_factory import create_app, register_routers
from core.async_helpers import to_thread_safe

def slow_try_acquire_rate_limit(*args, **kwargs):
    # Simulate a slow synchronous write/contention (e.g. 150ms fsync/lock delay)
    time.sleep(0.15)
    return True

@pytest.mark.asyncio
async def test_health_probe_responsive_during_concurrent_writes(monkeypatch, tmp_path):
    # Setup slow mock for rate limit
    monkeypatch.setattr(core.rate_limit, "try_acquire_rate_limit", slow_try_acquire_rate_limit)
    
    # Configure test environment
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "test-token-with-at-least-32-characters")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))
    
    from core.shared_store import init_schema
    init_schema(tmp_path / "data" / "shared_state.db")
    
    app = create_app(test_mode=True)
    register_routers(app, data_dir=tmp_path / "data")
    
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Fire 20 slow database writes concurrently on our SQLITE_IO_EXECUTOR
        write_tasks = [to_thread_safe(slow_try_acquire_rate_limit) for _ in range(20)]
        
        # Concurrently poll /api/v1/health/live 15 times with 15ms intervals
        health_latencies = []
        async def poll_health():
            for _ in range(15):
                start = time.perf_counter()
                res = await client.get("/api/v1/health/live")
                latency = (time.perf_counter() - start) * 1000
                health_latencies.append(latency)
                assert res.status_code == 200
                await asyncio.sleep(0.015)
                
        # Run everything in parallel
        await asyncio.gather(
            asyncio.gather(*write_tasks),
            poll_health()
        )
        
        # Assert responsiveness: because writes are delegated to a thread pool,
        # the event-loop remains free, so health probes should take < 100ms.
        max_latency = max(health_latencies)
        assert max_latency < 100, f"Event loop stalled! Max health probe latency was {max_latency:.1f}ms (expected < 100ms)"
