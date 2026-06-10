"""When a handler raises APIError with a structured detail dict, the global
4xx exception handler must surface the original code/message/field instead of
stringifying the dict and overwriting the code with HTTP_<status>."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.error_handlers import register_exception_handlers
from core.responses import APIError


@pytest.fixture
def client():
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    def _boom():
        raise APIError(
            status_code=400,
            code="CUSTOM_CODE",
            message="custom message",
            field="my_field",
        )

    return TestClient(app, raise_server_exceptions=False)


def test_api_error_4xx_preserves_code(client):
    r = client.get("/boom")
    assert r.status_code == 400
    body = r.json()
    assert body["error"]["code"] == "CUSTOM_CODE"


def test_api_error_4xx_preserves_message_not_stringified_dict(client):
    r = client.get("/boom")
    body = r.json()
    msg = body["error"]["message"]
    assert msg == "custom message"
    assert "{" not in msg, f"detail dict was stringified into message: {msg!r}"


def test_api_error_4xx_preserves_field(client):
    r = client.get("/boom")
    assert r.json()["error"]["field"] == "my_field"
