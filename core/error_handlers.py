"""Generic exception handlers + correlation_id (Phase 01 Cycle 6).

`register_exception_handlers(app)`:
  - Catches all unhandled exceptions and HTTPException
  - 5xx responses: replaced with generic message — never leak exception text,
    stack traces, file paths, or internal IPs
  - 4xx responses: detail preserved (user-facing — tells caller what's wrong)
  - Every error response carries `correlation_id` (UUID4) in body AND in
    X-Correlation-ID + X-Request-ID headers, so ops can grep server logs
  - Inbound X-Request-ID / X-Correlation-ID is echoed only when it's a valid
    UUID4; garbage is replaced with a fresh UUID4 to prevent log injection
  - Full traceback is logged server-side with the correlation_id so operators
    can find the real error from the opaque ID returned to the client
"""
from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("rag.errors")

_UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)

GENERIC_500_MESSAGE = (
    "An internal error occurred. Please retry or contact the administrator "
    "with the correlation_id below."
)

# Strip filesystem paths that would leak host layout (drive letters, usernames,
# model filenames). Route-style paths like /api/v1/health are NOT sensitive and
# must survive — only redact Windows drive paths and POSIX paths rooted at a
# known sensitive directory.
_WINDOWS_PATH_RE = re.compile(r"[A-Za-z]:\\[^\s'\"]*")
_POSIX_SENSITIVE_PATH_RE = re.compile(
    r"/(?:home|Users|root|tmp|var|opt|etc|mnt|usr)/[^\s'\"]*"
)
_REDACTED = "<path>"


def _redact_paths(text: str) -> str:
    """Replace absolute filesystem paths in a message with a placeholder."""
    if not text:
        return text
    text = _WINDOWS_PATH_RE.sub(_REDACTED, text)
    text = _POSIX_SENSITIVE_PATH_RE.sub(_REDACTED, text)
    return text


def _correlation_id_for(request: Request) -> str:
    """Echo a valid inbound UUID4 X-Request-ID; otherwise mint a fresh one.

    Rejecting non-UUID inbound IDs prevents log-injection (a client could
    otherwise plant `\nDROP TABLE` into log lines that include the cid).
    """
    inbound = (
        request.headers.get("X-Request-ID")
        or request.headers.get("X-Correlation-ID")
    )
    if inbound and _UUID4_RE.match(inbound):
        return inbound.lower()
    return str(uuid.uuid4())


def _envelope(code: str, message: str, status_code: int, correlation_id: str, field=None) -> JSONResponse:
    body = {
        "success": False,
        "data": None,
        "error": {
            "code": code,
            "message": message,
            "field": field,
            "details": None,
        },
        "timestamp": datetime.now().isoformat(),
        # request_id mirrors correlation_id so this envelope matches the
        # core.responses.error_response envelope key-for-key.
        "request_id": correlation_id,
        "correlation_id": correlation_id,
    }
    return JSONResponse(
        status_code=status_code,
        content=body,
        headers={
            "X-Correlation-ID": correlation_id,
            "X-Request-ID": correlation_id,
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register sanitizing exception handlers on the FastAPI app."""

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(request: Request, exc: StarletteHTTPException):
        cid = _correlation_id_for(request)
        if exc.status_code >= 500:
            # Server-side errors must NEVER leak internals to the client
            logger.error(
                "[correlation_id=%s] HTTP %d on %s %s: %r",
                cid,
                exc.status_code,
                request.method,
                request.url.path,
                exc.detail,
                exc_info=exc,
            )
            return _envelope(
                code="INTERNAL_ERROR",
                message=GENERIC_500_MESSAGE,
                status_code=exc.status_code,
                correlation_id=cid,
            )
        # 4xx: detail is the contract. A structured APIError carries a dict with
        # code/message/field — surface those instead of stringifying the dict.
        # A plain-string detail keeps the legacy HTTP_<status> envelope.
        if isinstance(exc.detail, dict):
            return _envelope(
                code=exc.detail.get("code") or f"HTTP_{exc.status_code}",
                message=_redact_paths(str(exc.detail.get("message", ""))),
                status_code=exc.status_code,
                correlation_id=cid,
                field=exc.detail.get("field"),
            )
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        detail = _redact_paths(detail)
        return _envelope(
            code=f"HTTP_{exc.status_code}",
            message=detail,
            status_code=exc.status_code,
            correlation_id=cid,
        )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception):
        cid = _correlation_id_for(request)
        logger.error(
            "[correlation_id=%s] Unhandled %s on %s %s",
            cid,
            type(exc).__name__,
            request.method,
            request.url.path,
            exc_info=exc,
        )
        return _envelope(
            code="INTERNAL_ERROR",
            message=GENERIC_500_MESSAGE,
            status_code=500,
            correlation_id=cid,
        )
