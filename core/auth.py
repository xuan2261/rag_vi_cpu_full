"""Bearer-token admin authentication dependency (Phase 01).

Single source of truth for mutation-endpoint gating. Used as a
router-level dependency so all admin routes are guarded uniformly:
    router = APIRouter(dependencies=[Depends(require_admin)])

Public read endpoints (`/`, `/static/*`, `/api/v1/health/*`, `/ask*`)
explicitly opt out by NOT including this dependency.

Token storage: HVHQ_ADMIN_TOKEN env var. Generate via
`python scripts/generate_admin_token.py`. Empty -> admin endpoints
disabled (return 503).
"""
from __future__ import annotations

import hmac
import logging
import os
from typing import Optional

from fastapi import Header, HTTPException

_log = logging.getLogger(__name__)

MIN_TOKEN_LEN = 32
_BEARER_PREFIX = "Bearer "  # Strict: capital B + single space (RFC 6750 strict mode)


def validate_token_strength() -> None:
    """Boot-time token strength check.

    Behaviour:
      * Empty / unset token -> log warning ('admin DISABLED'); service runs.
        Mutation endpoints will return 503 in this state.
      * Token shorter than MIN_TOKEN_LEN chars -> raise RuntimeError so the
        operator fixes the misconfiguration before serving traffic.
      * Otherwise -> log info ('admin ENABLED', len=N).

    Called from `core.app_factory.create_app` before middleware registration.
    """
    expected = os.getenv("HVHQ_ADMIN_TOKEN", "")
    if not expected:
        _log.warning(
            "[STARTUP] Admin auth: DISABLED -- set HVHQ_ADMIN_TOKEN to enable "
            "mutation endpoints"
        )
        return
    if len(expected) < MIN_TOKEN_LEN:
        raise RuntimeError(
            f"HVHQ_ADMIN_TOKEN must be >= {MIN_TOKEN_LEN} chars "
            f"(got {len(expected)}). Generate via "
            "`python scripts/generate_admin_token.py`."
        )
    if len(expected) > MAX_ADMIN_TOKEN_LEN:
        raise RuntimeError(
            f"HVHQ_ADMIN_TOKEN must be <= {MAX_ADMIN_TOKEN_LEN} chars "
            f"(got {len(expected)})."
        )
    _log.info("[STARTUP] Admin auth: ENABLED (token len=%d)", len(expected))


MAX_ADMIN_TOKEN_LEN = 256


def constant_time_equal(presented: str, expected: str, max_len: int = MAX_ADMIN_TOKEN_LEN) -> bool:
    """Truncate + pad both inputs to exactly max_len, run ONE compare_digest.

    MAX_ADMIN_TOKEN_LEN bounds the constant-time work; tokens longer than this
    can't be admin tokens by definition.
    """
    pres = (presented or "")[:max_len].ljust(max_len, "\x00")
    exp = (expected or "")[:max_len].ljust(max_len, "\x00")
    match = hmac.compare_digest(pres, exp)
    
    # Length-equality check AFTER compare_digest does not leak timing
    # (compare_digest already ran for full max_len).
    presented_len = len(presented or "")
    expected_len = len(expected or "")
    return (
        match
        and presented_len == expected_len
        and presented_len <= max_len
        and expected_len <= max_len
    )


def require_admin(authorization: Optional[str] = Header(None)) -> None:
    """FastAPI dependency: enforce Bearer admin token on mutation endpoints.

    Status semantics:
      503 - HVHQ_ADMIN_TOKEN unset (admin disabled by configuration)
      401 - Authorization header missing/empty/wrong scheme/empty token
      403 - Token provided but invalid (length mismatch or compare fail)
    """
    expected = os.getenv("HVHQ_ADMIN_TOKEN", "")
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Admin endpoints disabled (HVHQ_ADMIN_TOKEN not set)",
        )

    if not authorization or not authorization.startswith(_BEARER_PREFIX):
        # Wrong scheme, missing, lowercase 'bearer ', tab separator, etc.
        raise HTTPException(
            status_code=401,
            detail="Missing or malformed Authorization: expected 'Bearer <token>'",
        )

    token = authorization[len(_BEARER_PREFIX):]
    if not token:
        raise HTTPException(status_code=401, detail="Empty bearer token")

    if not constant_time_equal(token, expected):
        raise HTTPException(status_code=403, detail="Invalid token")

    # Success: dependency returns None and FastAPI proceeds.
