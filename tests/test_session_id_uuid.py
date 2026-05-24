"""Cycle 14 — /ask/session/{id} shape validation (Phase 01) updated for Sprint 3.

Validates session_id shape constraints using SESSION_ID_PATTERN (alphanumeric, dash, underscore, 1-64 chars)
and supports require_admin auth headers.
"""
from __future__ import annotations

import pytest

# Session ID must be alphanumeric, dash, underscore, 1-64 chars.
# These inputs violate this constraint.
INVALID_SESSION_IDS = [
    "  ",
    "a" * 200,
    "user@admin",
    "sess-invalid@id",
    "sess-1716300000.abcdef12",  # contains dot
]

TRAVERSAL_SESSION_IDS = [
    "../etc/passwd",
    "..%2Fetc%2Fpasswd",
    "sess-1716300000/abcdef12",  # contains slash (blocked by router -> 404)
]


@pytest.mark.parametrize("bad_id", INVALID_SESSION_IDS)
def test_get_session_rejects_non_uuid(auth_client_with_routers, bad_id):
    """Server must validate session_id shape EXPLICITLY before lookup.
    A 404 (session-not-found) is not enough — input must be rejected at
    the path-validator level (422) so it never lands in logs or store.
    """
    r = auth_client_with_routers.get(f"/ask/session/{bad_id}")
    assert r.status_code == 422, (
        f"GET /ask/session/{bad_id!r} returned {r.status_code} — expected "
        "422 for malformed session_id"
    )


@pytest.mark.parametrize("bad_id", INVALID_SESSION_IDS)
def test_delete_session_rejects_non_uuid(auth_client_with_routers, bad_id):
    r = auth_client_with_routers.request("DELETE", f"/ask/session/{bad_id}")
    assert r.status_code == 422


@pytest.mark.parametrize("bad_id", TRAVERSAL_SESSION_IDS)
def test_traversal_session_id_does_not_reach_handler(auth_client_with_routers, bad_id):
    r = auth_client_with_routers.get(f"/ask/session/{bad_id}")
    assert r.status_code in (404, 422)  # traversal might be blocked by router (404) or validated (422)
    assert "root:" not in r.text
    r = auth_client_with_routers.request("DELETE", f"/ask/session/{bad_id}")
    assert r.status_code in (404, 422)


def test_valid_session_id_is_accepted(auth_client_with_routers):
    """A well-formed session ID reaches the handler (returns 404 since session doesn't exist)."""
    r = auth_client_with_routers.get("/ask/session/sess-1716300000-abcdef12")
    assert r.status_code == 404


class TestServerGeneratedSession:
    def test_clear_history_with_random_session_id_succeeds(self, auth_client_with_routers):
        r = auth_client_with_routers.post(
            "/ask/clear-history",
            json={"session_id": "sess-1716300000-abcdef12"},
        )
        assert r.status_code == 200
        assert r.json()["success"] is False
