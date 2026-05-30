"""Cycle 3 — Drift-proof router-level auth (Phase 01).

Closes:
  H1-sec — every mutation/admin endpoint outside PUBLIC_ALLOWLIST MUST go
           through `require_admin`. Walks app.routes at runtime so a future
           PR that drops auth on a new endpoint cannot land green.
"""
from __future__ import annotations

from typing import Iterable, Set, Tuple

import pytest


# Public surface: explicitly enumerated. Adding to this list is a security
# decision and should be reviewed in PR.
PUBLIC_ALLOWLIST: Set[Tuple[str, str]] = {
    ("GET", "/"),
    # /static/{path:path} only mounts when the static_dir exists; not in
    # test_mode by default. We use client_with_routers (no static dir) here.
    ("GET", "/api/v1/health"),
    ("GET", "/api/v1/health/live"),
    ("GET", "/api/v1/health/ready"),
    ("HEAD", "/api/v1/health"),
    ("HEAD", "/api/v1/health/live"),
    ("HEAD", "/api/v1/health/ready"),
    ("HEAD", "/"),
    ("POST", "/ask"),
    ("POST", "/ask/stream"),
    ("POST", "/ask/clear-history"),
    ("GET", "/ask/intents"),
    ("POST", "/ask/classify"),
    ("GET", "/ask/session/{session_id}"),
    ("DELETE", "/ask/session/{session_id}"),
    ("GET", "/ask/sessions/stats"),
    # Public read endpoints (Phase 01 / C1 — PUBLIC + REDACT). The chat UI
    # calls these with no token. GET /models body is path-redacted. Adding
    # anything else here is a security decision — keep to exactly these two.
    ("GET", "/kbs"),
    ("GET", "/models"),
    # Redacted-shape analytics overview — verified safe per Cycle 4 audit
    ("GET", "/api/analytics/overview"),
}


def _walk_dependencies(dep) -> Iterable:
    """Yield every Dependant node in a FastAPI dependency tree."""
    if dep is None:
        return
    yield dep
    for sub in getattr(dep, "dependencies", []) or []:
        yield from _walk_dependencies(sub)


def _has_require_admin(route, require_admin_callable) -> bool:
    """True if require_admin appears anywhere in the route's dependency tree."""
    dep = getattr(route, "dependant", None)
    if dep is None:
        return False
    for node in _walk_dependencies(dep):
        if getattr(node, "call", None) is require_admin_callable:
            return True
    return False


def _enumerate_routes(app):
    """Yield (method, path, route_obj) for every concrete HTTP route."""
    for route in app.routes:
        methods = getattr(route, "methods", None)
        path = getattr(route, "path", None)
        if not methods or not path:
            continue
        for method in methods:
            yield method, path, route


class TestAuthRouteEnumeration:
    def test_every_non_allowlisted_route_has_require_admin(self, client_with_routers):
        from core.auth import require_admin
        from core.app_factory import create_app, register_routers

        app = client_with_routers.app  # share the router-mounted app
        violations = []
        for method, path, route in _enumerate_routes(app):
            if (method, path) in PUBLIC_ALLOWLIST:
                continue
            if not _has_require_admin(route, require_admin):
                violations.append(f"{method} {path}")
        assert not violations, (
            "Routes missing require_admin (and not in allowlist):\n  "
            + "\n  ".join(sorted(violations))
            + "\nEither apply Depends(require_admin) at router level "
            "or add to PUBLIC_ALLOWLIST with explicit security justification."
        )

    def test_allowlist_routes_actually_exist(self, client_with_routers):
        """Reverse drift check — no stale entries in the allowlist."""
        app = client_with_routers.app
        actual = {(m, p) for m, p, _ in _enumerate_routes(app)}
        # HEAD methods are auto-added by Starlette for some GETs; tolerate.
        missing = []
        for entry in PUBLIC_ALLOWLIST:
            if entry in actual:
                continue
            method, path = entry
            if method == "HEAD" and ("GET", path) in actual:
                continue
            missing.append(entry)
        assert not missing, (
            "PUBLIC_ALLOWLIST entries no longer in app.routes "
            "(route renamed/deleted?):\n  "
            + "\n  ".join(f"{m} {p}" for m, p in missing)
        )
