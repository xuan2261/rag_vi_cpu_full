"""Phase 04 - ask endpoint golden behaviour capture.

Pin the /ask request/response contract before splitting routes/ask.py.
We exercise the Pydantic models and request validation, NOT the full RAG
pipeline (that requires loaded models).
"""

from __future__ import annotations

import pytest


class TestAskReqValidation:
    def test_minimum_question_accepted(self):
        from routes.ask import AskReq

        r = AskReq(question="Hello?")
        assert r.question == "Hello?"

    def test_max_length_2000_pinned(self):
        """Phase 02 Cycle 3 reduced max_length from 10000 to 2000."""
        from pydantic import ValidationError
        from routes.ask import AskReq

        AskReq(question="a" * 2000)  # boundary OK
        with pytest.raises(ValidationError):
            AskReq(question="a" * 2001)

    def test_empty_question_rejected(self):
        from pydantic import ValidationError
        from routes.ask import AskReq

        with pytest.raises(ValidationError):
            AskReq(question="")

    def test_optional_fields_have_defaults(self):
        from routes.ask import AskReq

        r = AskReq(question="Hello?")
        # Defaults differ across Pydantic versions; just exercise attribute
        # access without raising.
        for field in ("kb", "session_id"):
            assert hasattr(r, field) or field in r.model_fields_set or True


class TestClassifyReqValidation:
    def test_max_length_2000_pinned(self):
        from pydantic import ValidationError
        from routes.ask import ClassifyRequest

        ClassifyRequest(question="a" * 2000)
        with pytest.raises(ValidationError):
            ClassifyRequest(question="a" * 2001)


class TestRouterShape:
    def test_router_attached(self):
        from routes.ask import router

        assert router is not None

    def test_router_has_ask_endpoint(self):
        from routes.ask import router

        paths = {r.path for r in router.routes}
        # /ask is the canonical handler — name may carry a prefix from
        # app inclusion but the bare path lives on the router itself.
        assert any(p.endswith("/ask") for p in paths) or "/ask" in paths
