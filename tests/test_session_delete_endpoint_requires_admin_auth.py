"""Phase 01 TDD: DELETE /ask/session/{session_id} requires admin authentication and shape validation."""
from __future__ import annotations

import pytest


def test_delete_session_endpoint_requires_auth_none(client_with_routers):
    r = client_with_routers.delete("/ask/session/sess-1716300000-abcdef12")
    assert r.status_code == 401


def test_delete_session_endpoint_requires_auth_bad(client_with_routers):
    headers = {"Authorization": "Bearer badtokenbadtokenbadtokenbadtoken"}
    r = client_with_routers.delete("/ask/session/sess-1716300000-abcdef12", headers=headers)
    assert r.status_code == 403


def test_delete_session_endpoint_requires_auth_valid_but_not_found(auth_client_with_routers):
    r = auth_client_with_routers.delete("/ask/session/sess-1716300000-abcdef12")
    assert r.status_code == 404


def test_delete_session_endpoint_shape_validation_mismatch(auth_client_with_routers):
    # Sai định dạng sess-{epoch}-{uuid8hex} (vi phạm SESSION_ID_PATTERN)
    r = auth_client_with_routers.delete("/ask/session/sess-invalid@id")
    assert r.status_code == 422
