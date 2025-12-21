"""
Async Utilities for RAG System

Provides async patterns and utilities for improved concurrency.
Note: For CPU-bound operations (LLM inference, embedding), sync functions
are often more appropriate. Use async for I/O-bound operations.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
from typing import Any, Callable, TypeVar

T = TypeVar("T")

# Thread pool for running CPU-bound operations
_thread_pool = ThreadPoolExecutor(max_workers=4)


def get_thread_pool() -> ThreadPoolExecutor:
    """Get the global thread pool executor"""
    return _thread_pool


async def run_in_thread(func: Callable[..., T], *args, **kwargs) -> T:
    """
    Run a synchronous function in a thread pool.

    Useful for CPU-bound operations that would block the event loop.

    Example:
        result = await run_in_thread(expensive_computation, arg1, arg2)
    """
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(_thread_pool, lambda: func(*args, **kwargs))


def async_wrap(func: Callable[..., T]) -> Callable[..., "asyncio.Future[T]"]:
    """
    Decorator to wrap a sync function for async execution.

    Example:
        @async_wrap
        def slow_function():
            time.sleep(1)
            return "done"

        # Now can be awaited
        result = await slow_function()
    """

    @wraps(func)
    async def wrapper(*args, **kwargs):
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(_thread_pool, lambda: func(*args, **kwargs))

    return wrapper


async def gather_with_limit(
    coros: list,
    limit: int = 5,
    return_exceptions: bool = True,
) -> list:
    """
    Run coroutines with a concurrency limit.

    Example:
        results = await gather_with_limit(
            [fetch_data(url) for url in urls],
            limit=10
        )
    """
    semaphore = asyncio.Semaphore(limit)

    async def limited_coro(coro):
        async with semaphore:
            return await coro

    return await asyncio.gather(
        *[limited_coro(c) for c in coros],
        return_exceptions=return_exceptions,
    )


class AsyncBatchProcessor:
    """
    Process items in batches asynchronously.

    Example:
        processor = AsyncBatchProcessor(batch_size=10)
        results = await processor.process(
            items=[1, 2, 3, ...],
            process_func=async_process_item
        )
    """

    def __init__(self, batch_size: int = 10, max_concurrent: int = 3):
        self.batch_size = batch_size
        self.max_concurrent = max_concurrent

    async def process(
        self,
        items: list,
        process_func: Callable[[list], Any],
    ) -> list:
        """Process items in batches"""
        results = []
        batches = [
            items[i : i + self.batch_size]
            for i in range(0, len(items), self.batch_size)
        ]

        for i in range(0, len(batches), self.max_concurrent):
            concurrent_batches = batches[i : i + self.max_concurrent]
            batch_results = await asyncio.gather(
                *[process_func(batch) for batch in concurrent_batches],
                return_exceptions=True,
            )
            results.extend(batch_results)

        return results


async def timeout_wrapper(
    coro,
    timeout_seconds: float,
    default: Any = None,
) -> Any:
    """
    Wrap a coroutine with a timeout.

    Example:
        result = await timeout_wrapper(
            slow_operation(),
            timeout_seconds=5.0,
            default="timeout"
        )
    """
    try:
        return await asyncio.wait_for(coro, timeout=timeout_seconds)
    except asyncio.TimeoutError:
        return default


class AsyncRetry:
    """
    Retry decorator for async functions.

    Example:
        @AsyncRetry(max_attempts=3, delay=1.0)
        async def flaky_operation():
            ...
    """

    def __init__(
        self,
        max_attempts: int = 3,
        delay: float = 1.0,
        backoff: float = 2.0,
        exceptions: tuple = (Exception,),
    ):
        self.max_attempts = max_attempts
        self.delay = delay
        self.backoff = backoff
        self.exceptions = exceptions

    def __call__(self, func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            delay = self.delay
            last_exception = None

            for attempt in range(self.max_attempts):
                try:
                    return await func(*args, **kwargs)
                except self.exceptions as e:
                    last_exception = e
                    if attempt < self.max_attempts - 1:
                        await asyncio.sleep(delay)
                        delay *= self.backoff

            raise last_exception

        return wrapper


def cleanup_thread_pool():
    """Cleanup the thread pool on shutdown"""
    _thread_pool.shutdown(wait=True)
