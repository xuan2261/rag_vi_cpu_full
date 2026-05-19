"""Phase 02 Cycle 5 — SSE disconnect awareness.

The /ask/stream endpoint must:
  1. Be an async coroutine function (so it can pass `request: Request`).
  2. Pull `request: Request` so the handler can poll `request.is_disconnected()`.
  3. Have an async wrapper exposed by `routes.ask_streaming_handler` that
     polls `request.is_disconnected()` between chunks of the underlying
     sync generator — bounding wasted work after a client hangs up.
"""

from __future__ import annotations

import inspect

import pytest


class TestEndpointShape:
    def test_endpoint_is_async(self):
        from routes.ask import api_ask_stream

        assert inspect.iscoroutinefunction(api_ask_stream), (
            "api_ask_stream must be `async def` to receive Request and check disconnect"
        )

    def test_endpoint_accepts_request(self):
        from routes.ask import api_ask_stream

        sig = inspect.signature(api_ask_stream)
        params = sig.parameters
        assert "request" in params, (
            f"api_ask_stream must accept `request: Request` parameter; got {list(params)}"
        )


class TestHandlerDisconnectCheck:
    def test_async_wrapper_exists(self):
        from routes import ask_streaming_handler

        assert hasattr(ask_streaming_handler, "create_streaming_response_generator_async"), (
            "ask_streaming_handler must expose async wrapper "
            "`create_streaming_response_generator_async`"
        )
        wrapper = ask_streaming_handler.create_streaming_response_generator_async
        assert inspect.isasyncgenfunction(wrapper), (
            "create_streaming_response_generator_async must be `async def` generator"
        )

    def test_handler_references_is_disconnected(self):
        from routes import ask_streaming_handler

        source = inspect.getsource(ask_streaming_handler)
        assert "is_disconnected" in source, (
            "ask_streaming_handler must call request.is_disconnected() to short-circuit "
            "after the client hangs up"
        )

    def test_handler_uses_to_thread_for_sync_iteration(self):
        """Polling is_disconnected between sync-generator chunks requires
        offloading the blocking `next()` call so the event loop can run."""
        from routes import ask_streaming_handler

        source = inspect.getsource(ask_streaming_handler)
        assert "to_thread" in source or "run_in_executor" in source, (
            "Async wrapper must offload sync-generator iteration via "
            "asyncio.to_thread (or run_in_executor) so is_disconnected can fire"
        )
