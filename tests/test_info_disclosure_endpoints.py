"""Cycle 4 — Info-disclosure gating (Phase 01).

Closes:
  H4-sec — every read endpoint that could leak prompt templates, model
           paths, embeddings config, debug session contents, or query
           history is either auth-gated (401 unauth) OR returns a redacted
           shape (no PII / no internals).

Most paths are already covered by Cycle 3 router-level auth; this test
encodes the public/admin contract so a future PR cannot silently flip a
read from admin to public.
"""
from __future__ import annotations

import pytest


# Endpoints expected to require auth: walk app.routes already proves this,
# but parametrize the disclosure paths from the plan to lock the contract.
INFO_DISCLOSURE_ENDPOINTS = [
    "/api/v1/status",
    "/prompts/",
    "/api/analytics/recent",
    "/api/analytics/popular-words",
    "/api/analytics/timeseries",
    "/api/v1/metrics",
    "/api/v1/metrics/json",
    "/embedding/consistency/check-all",
    "/embedding/models/compare",
    "/migration/status",
    "/debug/files",
    "/debug/sessions",
]


SENSITIVE_MARKERS = (
    "/home/",
    "C:\\\\",
    ".gguf",
)


@pytest.mark.parametrize("path", INFO_DISCLOSURE_ENDPOINTS)
def test_info_disclosure_path_requires_auth(client_with_routers, path):
    """Unauth GET must be 401 — no body leak even on the error path."""
    r = client_with_routers.get(path)
    assert r.status_code == 401, (
        f"GET {path} returned {r.status_code} without auth — expected 401."
    )
    body = r.text
    for marker in SENSITIVE_MARKERS:
        assert marker not in body, (
            f"401 body for {path} leaks sensitive marker {marker!r}: {body!r}"
        )


class TestPublicAnalyticsOverview:
    """The single public read endpoint — verify redacted shape."""

    def test_overview_is_public(self, client_with_routers):
        r = client_with_routers.get("/api/analytics/overview")
        assert r.status_code == 200

    def test_overview_does_not_leak_query_text(self, client_with_routers):
        """Aggregate-only — no question text or session_ids in response."""
        from routes.analytics import record_query
        record_query(
            question="What is the secret nuclear launch code?",
            kb="default",
            response_time=0.5,
            num_sources=3,
            session_id="user-secret-session-xyz",
        )
        r = client_with_routers.get("/api/analytics/overview")
        assert r.status_code == 200
        body = r.text
        assert "nuclear" not in body.lower()
        assert "user-secret-session-xyz" not in body
        # Aggregate stats only
        data = r.json()
        assert "stats" in data
        assert "questions" not in data
        assert "queries" not in data
        assert "session_id" not in data["stats"]
