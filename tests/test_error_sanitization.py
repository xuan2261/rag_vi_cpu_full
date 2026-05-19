"""Cycle 6 — Error sanitization + correlation_id (Phase 01).

Closes:
  H4-sec partial — internal error responses must NOT leak raw exception text,
                   stack traces, or file paths.
  Adds opaque UUID4 correlation_id to every error so ops can grep server logs.
"""
from __future__ import annotations

import re
import uuid

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient


UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


@pytest.fixture
def error_app():
    """Minimal app with handlers registered + endpoints that raise on demand."""
    from core.error_handlers import register_exception_handlers

    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom-runtime")
    def boom_runtime():
        raise RuntimeError("secret database password=hunter2 at /etc/secrets.yml line 42")

    @app.get("/boom-zero")
    def boom_zero():
        return 1 / 0

    @app.get("/boom-keyerror")
    def boom_keyerror():
        d: dict = {}
        return d["NUCLEAR_LAUNCH_CODE"]

    @app.get("/boom-http500")
    def boom_http500():
        raise HTTPException(status_code=500, detail="connection refused tcp://10.0.0.5:5432")

    @app.get("/boom-http404")
    def boom_http404():
        raise HTTPException(status_code=404, detail="kb 'foo' not found")

    @app.get("/boom-http400")
    def boom_http400():
        raise HTTPException(status_code=400, detail="bad input: q must be < 2000 chars")

    return TestClient(app, raise_server_exceptions=False)


class TestUnhandledExceptionsAreSanitized:
    def test_runtime_error_returns_500_with_generic_body(self, error_app):
        r = error_app.get("/boom-runtime")
        assert r.status_code == 500
        body = r.json()
        # Generic, fixed message — no leakage of exception class, args, or paths
        assert "hunter2" not in r.text
        assert "/etc/secrets" not in r.text
        assert "RuntimeError" not in r.text
        assert "Traceback" not in r.text
        # Required envelope fields
        assert body["success"] is False
        assert body["error"]["code"] == "INTERNAL_ERROR"
        assert isinstance(body["error"]["message"], str) and body["error"]["message"]

    def test_correlation_id_is_uuid4(self, error_app):
        r = error_app.get("/boom-runtime")
        cid = r.json().get("correlation_id")
        assert isinstance(cid, str)
        assert UUID4_RE.match(cid), f"correlation_id is not UUID4: {cid!r}"
        # Must be parseable
        uuid.UUID(cid, version=4)

    def test_correlation_id_also_in_response_header(self, error_app):
        r = error_app.get("/boom-runtime")
        body_cid = r.json()["correlation_id"]
        header_cid = r.headers.get("X-Correlation-ID") or r.headers.get("X-Request-ID")
        assert header_cid == body_cid

    def test_correlation_id_unique_per_request(self, error_app):
        r1 = error_app.get("/boom-runtime")
        r2 = error_app.get("/boom-runtime")
        assert r1.json()["correlation_id"] != r2.json()["correlation_id"]

    def test_zero_division_sanitized(self, error_app):
        r = error_app.get("/boom-zero")
        assert r.status_code == 500
        assert "ZeroDivision" not in r.text
        assert "division by zero" not in r.text

    def test_keyerror_does_not_leak_dict_key(self, error_app):
        r = error_app.get("/boom-keyerror")
        assert r.status_code == 500
        assert "NUCLEAR_LAUNCH_CODE" not in r.text


class TestHTTPExceptionHandling:
    def test_http_500_detail_is_redacted(self, error_app):
        """5xx HTTPExceptions also get sanitized — detail may leak internals."""
        r = error_app.get("/boom-http500")
        assert r.status_code == 500
        assert "10.0.0.5" not in r.text
        assert "tcp://" not in r.text
        assert "connection refused" not in r.text
        cid = r.json()["correlation_id"]
        assert UUID4_RE.match(cid)

    def test_http_404_detail_is_preserved(self, error_app):
        """4xx is user-facing — detail must pass through (it tells caller what's wrong)."""
        r = error_app.get("/boom-http404")
        assert r.status_code == 404
        body = r.json()
        # Detail is preserved (the whole point of 4xx)
        assert "foo" in r.text or "not found" in r.text.lower()
        # Still gets a correlation_id (helpful when user reports)
        cid = body.get("correlation_id")
        assert cid is None or UUID4_RE.match(cid)

    def test_http_400_detail_is_preserved(self, error_app):
        r = error_app.get("/boom-http400")
        assert r.status_code == 400
        assert "bad input" in r.text.lower() or "2000" in r.text


class TestRequestIDPropagation:
    def test_inbound_x_request_id_is_echoed(self, error_app):
        """If client sends X-Request-ID, the handler should reuse it as correlation_id."""
        my_id = "11111111-2222-4333-8444-555555555555"
        r = error_app.get("/boom-runtime", headers={"X-Request-ID": my_id})
        assert r.json()["correlation_id"] == my_id

    def test_inbound_garbage_request_id_is_replaced(self, error_app):
        """Reject invalid inbound IDs — generate fresh UUID4 instead."""
        r = error_app.get("/boom-runtime", headers={"X-Request-ID": "not-a-uuid; DROP TABLE users"})
        cid = r.json()["correlation_id"]
        assert UUID4_RE.match(cid)
        # Make sure the garbage didn't reach the response
        assert "DROP TABLE" not in r.text


class TestServerSideLogging:
    def test_full_traceback_logged_server_side(self, error_app, caplog):
        """Operator must be able to grep correlation_id in logs and find the real error."""
        import logging
        with caplog.at_level(logging.ERROR):
            r = error_app.get("/boom-runtime")
        cid = r.json()["correlation_id"]
        # The correlation_id must appear in some log record
        joined = "\n".join(rec.getMessage() for rec in caplog.records)
        assert cid in joined, f"correlation_id {cid} not in server logs"
        # And the original exception text must be in logs (so ops can debug)
        assert "hunter2" in joined or "RuntimeError" in joined
