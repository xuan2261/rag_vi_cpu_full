"""Phase 04 - ask streaming golden (C3-refac).

Pin the SSE generator interface so the routes/ask.py split keeps the
async-streaming contract from Phase 02 Cycle 5 intact.
"""

from __future__ import annotations

import inspect

import pytest


class TestStreamingHandlerExports:
    def test_async_generator_factory_exists(self):
        from routes.ask_streaming_handler import (
            create_streaming_response_generator_async,
        )

        # Phase 02 Cycle 5 contract: async-friendly generator factory.
        assert callable(create_streaming_response_generator_async)

    def test_factory_is_async_def(self):
        from routes.ask_streaming_handler import (
            create_streaming_response_generator_async,
        )

        assert inspect.iscoroutinefunction(
            create_streaming_response_generator_async
        ) or inspect.isasyncgenfunction(
            create_streaming_response_generator_async
        )

    def test_sync_factory_still_present_for_back_compat(self):
        """Phase 02 left the original sync generator in place for non-FastAPI
        callers. The split must not delete it."""
        import routes.ask_streaming_handler as m

        assert hasattr(m, "create_streaming_response_generator")
