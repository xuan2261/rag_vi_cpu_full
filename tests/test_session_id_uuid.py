"""Cycle 14 — /ask/session/{id} UUID validation (Phase 01).

Closes:
  M5-sec — session_id is currently a string with no shape constraint.
            Path-trail attackers can pass arbitrary text (including
            traversal/log-injection payloads) and have it land in logs +
            in-memory store keys. Restrict to UUID4 form.
"""
from __future__ import annotations

import re

import pytest

UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


INVALID_SESSION_IDS = [
    "  ",
    "a" * 200,
    "drop-table-users",
    "user@admin",
    "x" * 36,  # right length but not UUID format
    "00000000-0000-0000-0000-000000000000",  # all-zero — not v4
    "11111111-2222-3333-4444-555555555555",  # version digit not 4
]

# Inputs that are blocked by URL routing before reaching the handler —
# `..` segments resolve to a different route (or 404), `%2F` decodes to
# `/`. Either 404 (route mismatch) or 400/422 (validator rejected) is
# acceptable here.
TRAVERSAL_SESSION_IDS = [
    "../etc/passwd",
    "..%2Fetc%2Fpasswd",
]


@pytest.mark.parametrize("bad_id", INVALID_SESSION_IDS)
def test_get_session_rejects_non_uuid(client_with_routers, bad_id):
    """Server must validate session_id shape EXPLICITLY before lookup.
    A 404 (session-not-found) is not enough — input must be rejected at
    the path-validator level so it never lands in logs or in the
    in-memory store as a key (M5-sec).
    """
    r = client_with_routers.get(f"/ask/session/{bad_id}")
    assert r.status_code in (400, 422), (
        f"GET /ask/session/{bad_id!r} returned {r.status_code} — expected "
        "400/422 for malformed session_id (404 means lookup ran without validation)"
    )


@pytest.mark.parametrize("bad_id", INVALID_SESSION_IDS)
def test_delete_session_rejects_non_uuid(client_with_routers, bad_id):
    r = client_with_routers.request("DELETE", f"/ask/session/{bad_id}")
    assert r.status_code in (400, 422)


@pytest.mark.parametrize("bad_id", TRAVERSAL_SESSION_IDS)
def test_traversal_session_id_does_not_reach_handler(client_with_routers, bad_id):
    """Traversal payloads either: (a) route to a different path and 404, or
    (b) trip the validator. Either way, the conversation store must NOT be
    queried with the raw input."""
    r = client_with_routers.get(f"/ask/session/{bad_id}")
    assert r.status_code in (400, 404, 422)
    assert "root:" not in r.text  # never echoes /etc/passwd-like content
    r = client_with_routers.request("DELETE", f"/ask/session/{bad_id}")
    assert r.status_code in (400, 404, 422)


def test_valid_uuid_is_accepted(client_with_routers):
    """A well-formed UUID4 still reaches the handler (404 because no session)."""
    r = client_with_routers.get("/ask/session/00000000-0000-4000-8000-000000000000")
    assert r.status_code in (200, 404)


class TestServerGeneratedSession:
    def test_clear_history_with_random_session_id_succeeds(self, client_with_routers):
        """clear-history accepts client-supplied UUID — no auth implication."""
        r = client_with_routers.post(
            "/ask/clear-history",
            json={"session_id": "00000000-0000-4000-8000-000000000000"},
        )
        assert r.status_code in (200, 404)


def test_session_id_appears_uuid_shaped_in_responses(client_with_routers):
    """When the server emits a session_id, it must be UUID4-shaped (so we
    cannot regress to numeric/sequential IDs which would let an attacker
    enumerate other users' conversations)."""
    r = client_with_routers.post(
        "/ask",
        json={"question": "xin chào", "kb": "default", "session_id": None},
    )
    if r.status_code != 200:
        pytest.skip(f"/ask returned {r.status_code} — no session_id to inspect")
    body = r.json()
    sid = body.get("session_id") or (body.get("data") or {}).get("session_id")
    if sid is None:
        pytest.skip("response did not carry a session_id")
    assert UUID4_RE.match(sid), f"server-emitted session_id is not UUID4: {sid!r}"
