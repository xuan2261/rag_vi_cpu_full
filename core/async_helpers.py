import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable
from core.rag_logger import rag_logger

# Dedicated executor for blocking SQLite + JSON-file I/O.
# Sized to absorb ~busy_timeout-bounded SQLite contention without starving
# FastAPI's default threadpool (which serves sync def routes).
SQLITE_IO_EXECUTOR = ThreadPoolExecutor(
    max_workers=16,
    thread_name_prefix="sqlite-io",
)

async def to_thread_safe(func: Callable, *args, _slow_warn_ms: int = 100, **kwargs) -> Any:
    """Run blocking I/O on a dedicated executor. Logs slow calls. Propagates exceptions."""
    loop = asyncio.get_running_loop()
    start = time.perf_counter()
    try:
        if kwargs:
            from functools import partial
            bound = partial(func, *args, **kwargs)
            return await loop.run_in_executor(SQLITE_IO_EXECUTOR, bound)
        return await loop.run_in_executor(SQLITE_IO_EXECUTOR, func, *args)
    finally:
        elapsed_ms = (time.perf_counter() - start) * 1000
        if elapsed_ms > _slow_warn_ms:
            rag_logger.warning("ASYNC", f"Slow blocking call: {func.__name__} {elapsed_ms:.0f}ms")
