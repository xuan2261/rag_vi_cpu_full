"""Output sanitization for answers returned to clients (Phase 01 Cycle 10).

Strips HTML script/iframe/style blocks, event handlers, and dangerous
URI schemes from LLM-generated answers and document chunk text before
they leave the server. Defense-in-depth -- the frontend should also
sanitize, but the server is the authoritative boundary.

bleach is preferred when available; otherwise we fall back to a regex-
based stripper that handles the H9-sec attack surface.
"""
from __future__ import annotations

import re
from typing import Optional

try:
    import bleach as _bleach  # type: ignore
    _BLEACH_AVAILABLE = True
except ImportError:  # pragma: no cover - dep optional
    _bleach = None
    _BLEACH_AVAILABLE = False

_ALLOWED_TAGS = ["b", "i", "u", "ul", "ol", "li", "p", "code", "pre",
                 "br", "strong", "em"]
_ALLOWED_ATTRS: dict = {}

# Block-tag pairs to strip entirely (with their content)
_BLOCK_TAGS = ["script", "iframe", "style", "object", "embed", "applet"]
_BLOCK_TAG_RE = re.compile(
    r"<(" + "|".join(_BLOCK_TAGS) + r")\b[^>]*>.*?</\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
_SELF_CLOSING_BLOCK_RE = re.compile(
    r"<(" + "|".join(_BLOCK_TAGS) + r")\b[^>]*/?>",
    re.IGNORECASE,
)
_EVENT_HANDLER_RE = re.compile(
    r"\s+on[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)",
    re.IGNORECASE,
)
_DANGEROUS_PROTOCOL_RE = re.compile(
    r"(?:javascript|vbscript|data)\s*:",
    re.IGNORECASE,
)
_SVG_TAG_RE = re.compile(
    r"<svg\b[^>]*>.*?</svg\s*>",
    re.IGNORECASE | re.DOTALL,
)


def sanitize_answer(text: Optional[str]) -> str:
    """Strip XSS vectors from an answer / document chunk.

    Returns "" for None/empty input. Idempotent.
    """
    if not text:
        return ""
    if not isinstance(text, str):
        return ""

    if _BLEACH_AVAILABLE:
        return _bleach.clean(
            text,
            tags=_ALLOWED_TAGS,
            attributes=_ALLOWED_ATTRS,
            strip=True,
        )

    # Regex fallback
    out = text
    out = _SVG_TAG_RE.sub("", out)
    out = _BLOCK_TAG_RE.sub("", out)
    out = _SELF_CLOSING_BLOCK_RE.sub("", out)
    out = _EVENT_HANDLER_RE.sub("", out)
    out = _DANGEROUS_PROTOCOL_RE.sub("", out)
    return out
