"""Output sanitization for answers returned to clients (Phase 01 Cycle 10).

Strips HTML script/iframe/style blocks, event handlers, and dangerous
URI schemes from LLM-generated answers and document chunk text before
they leave the server. Defense-in-depth -- the frontend should also
sanitize, but the server is the authoritative boundary.

nh3 is preferred when available; bleach is used as secondary fallback;
otherwise we fall back to a regex-based stripper that handles the H9-sec
attack surface.
"""
from __future__ import annotations

import html
import re
from typing import Optional

try:
    import nh3 as _nh3  # type: ignore
    _NH3_AVAILABLE = True
except ImportError:  # pragma: no cover - dep optional
    _nh3 = None
    _NH3_AVAILABLE = False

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
# Match an event handler (onX=...) when it follows a tag/attribute boundary:
# start-of-string, whitespace, '/', '"' or "'". The old regex required leading
# whitespace (\s+), so a handler glued after '/' (e.g. <img src=x/onerror=...>)
# or a quote (a="b"onmouseover=...) slipped through. Requiring on[a-z]+ (at
# least one letter after "on") keeps prose like "on=true" untouched. The
# boundary char is captured and restored so a glued attribute quote survives.
_EVENT_HANDLER_RE = re.compile(
    r"(^|[\s/\"'])on[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)",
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

    # Decode HTML entities FIRST so entity-encoded vectors (e.g. jav&#x61;script:)
    # collapse to the literal forms the denylist catches, and so already-escaped
    # tags (&lt;script&gt;) are decoded then stripped rather than surviving to be
    # re-decoded by the browser. Bounded loop defeats multi-level encoding;
    # html.unescape always terminates, the cap is belt-and-suspenders.
    out = text
    for _ in range(5):
        decoded = html.unescape(out)
        if decoded == out:
            break
        out = decoded

    # Always strip block tags (and their content) first to avoid leaving their inner script/style text
    out = _SVG_TAG_RE.sub("", out)
    out = _BLOCK_TAG_RE.sub("", out)
    out = _SELF_CLOSING_BLOCK_RE.sub("", out)

    if _NH3_AVAILABLE:
        out = _nh3.clean(out, tags=set(_ALLOWED_TAGS), attributes={})
    elif _BLEACH_AVAILABLE:
        out = _bleach.clean(
            out,
            tags=_ALLOWED_TAGS,
            attributes=_ALLOWED_ATTRS,
            strip=True,
        )

    # Restore the captured boundary char (\1) so a glued attribute quote or
    # the preceding whitespace survives while the handler itself is removed.
    out = _EVENT_HANDLER_RE.sub(r"\1", out)
    out = _DANGEROUS_PROTOCOL_RE.sub("", out)
    return out
