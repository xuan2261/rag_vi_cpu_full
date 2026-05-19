"""Cycle 3 — Strict 401 on auth-gated mutations (Phase 01).

Each parametrized endpoint must return 401 (NOT 422) when no token is
supplied. 422 means body validation ran before auth — which means the
Depends order is wrong and an attacker could oracle field shapes without
ever getting in.
"""
from __future__ import annotations

import pytest


# (method, path, body) — body shape minimal; goal is to verify auth runs first.
MUTATION_ENDPOINTS = [
    ("POST", "/kbs", {"name": "x"}),
    ("DELETE", "/kbs/x", None),
    ("POST", "/build-index", {}),
    ("POST", "/kbs/x/upload", None),
    ("DELETE", "/kbs/x/documents", None),
    ("POST", "/upload", None),
    ("POST", "/embedding/consistency/fix-all", {}),
    ("POST", "/embedding/models/validate", {"path": "x"}),
    ("DELETE", "/api/analytics/clear", None),
    ("DELETE", "/debug/sessions", None),
    ("POST", "/debug/breakpoints/x", None),
    ("POST", "/debug/config", {}),
    ("POST", "/logging/config", {}),
    ("POST", "/api/v1/cache/clear", None),
]


@pytest.mark.parametrize("method,path,body", MUTATION_ENDPOINTS)
def test_mutation_endpoint_requires_auth(client_with_routers, method, path, body):
    """No token → strict 401. NOT 422 (body-validated first), NOT 200 (open)."""
    kwargs = {}
    if body is not None:
        kwargs["json"] = body
    r = client_with_routers.request(method, path, **kwargs)
    assert r.status_code == 401, (
        f"{method} {path} returned {r.status_code} without auth. "
        f"Expected 401. 422 means body validation ran before the auth "
        f"dependency (Depends order wrong); 200 means the endpoint is "
        f"unprotected."
    )
