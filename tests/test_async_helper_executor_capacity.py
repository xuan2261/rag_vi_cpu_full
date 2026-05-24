import pytest
import time
import asyncio
from core.async_helpers import to_thread_safe

def block_task(delay=0.05):
    time.sleep(delay)
    return time.perf_counter()

@pytest.mark.asyncio
async def test_async_helper_executor_capacity():
    # SQLITE_IO_EXECUTOR limits to 16 workers.
    # If we dispatch 64 concurrent tasks, each taking 50ms:
    # Without limits, it takes ~50ms.
    # With 16 workers limit, it must execute in 4 sequential batches of 16, taking at least ~200ms.
    start = time.perf_counter()
    tasks = [to_thread_safe(block_task, 0.05) for _ in range(64)]
    results = await asyncio.gather(*tasks)
    elapsed = time.perf_counter() - start
    
    # 64 tasks / 16 workers = 4 batches. 4 * 0.05 = 0.20 seconds.
    # We assert that the execution time is at least 0.18s, proving bounded capacity.
    assert elapsed >= 0.18, f"Execution completed in {elapsed:.3f}s, which is too fast for 16-bounded workers!"
    assert len(results) == 64
