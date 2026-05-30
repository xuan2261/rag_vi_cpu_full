"""Cross-platform path safety helpers (Phase 01 Cycle 2).

safe_filename: validate a single filename component.
safe_join:     resolve user input under a base directory; reject any
                 path that escapes the base (.., absolute paths, UNC,
                 junctions, symlinks, URL-encoded traversal).

Both raise ValueError with a descriptive message on rejection.
"""
from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

# Reserved DOS device names (with optional extension)
_WINDOWS_RESERVED_RE = re.compile(
    r"^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(\..*)?$",
    re.IGNORECASE,
)

# Zero-width / directional override unicode chars (zero-width space,
# RTL/LTR overrides, BOM, etc.) used to forge filenames.
_DANGEROUS_UNICODE_RANGES = [
    (0x200B, 0x200F),
    (0x202A, 0x202E),
    (0x2060, 0x2064),
    (0x2066, 0x206F),
    (0xFEFF, 0xFEFF),
]


def _has_dangerous_unicode(s: str) -> bool:
    for ch in s:
        cp = ord(ch)
        for lo, hi in _DANGEROUS_UNICODE_RANGES:
            if lo <= cp <= hi:
                return True
    return False


_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._\- ]{1,200}$")


def safe_filename(name) -> str:
    """Validate and normalize a single filename component."""
    if not isinstance(name, str):
        raise ValueError("Filename must be a string")
    if not name:
        raise ValueError("Empty filename")

    if "\x00" in name:
        raise ValueError("Null byte in filename")
    if _has_dangerous_unicode(name):
        raise ValueError("Zero-width or directional-override char in filename")

    # NFC normalize so visually-identical NFD names cannot bypass the allowlist
    name = unicodedata.normalize("NFC", name)

    # Reject Windows device-namespace prefixes BEFORE we strip path components.
    if name.startswith(("\\?\\", "\\.\\", "//?/", "//./", "\\\\")):
        raise ValueError("UNC or device-namespace path not allowed in filename")

    # Reject NTFS ADS / drive prefix BEFORE basename strip:
    # `os.path.basename("a:b.txt")` on Windows returns "b.txt", losing the
    # colon. Check the raw input first.
    if ":" in name:
        raise ValueError("Colon in filename (NTFS Alternate Data Stream / drive)")

    # Strip path components -- caller wants the basename only
    base = os.path.basename(name.replace("\\", "/"))
    if not base:
        raise ValueError("Filename resolves to empty after stripping path")

    if base != base.rstrip(". "):
        raise ValueError("Filename has trailing dot or space (Windows-incompatible)")

    if _WINDOWS_RESERVED_RE.match(base):
        raise ValueError(f"Reserved Windows filename: {base!r}")

    if not _SAFE_FILENAME_RE.match(base):
        raise ValueError(f"Filename contains forbidden characters: {base!r}")

    return base


def safe_join(base, user_input: str) -> Path:
    """Resolve user_input under base. Reject anything that escapes base."""
    if not isinstance(user_input, str):
        raise ValueError("Path input must be a string")
    if not user_input:
        raise ValueError("Empty path input")

    # UNC detection BEFORE normalize (back- and forward-slash forms)
    if user_input.startswith(("\\\\", "//")):
        raise ValueError("UNC paths not allowed")

    if "\x00" in user_input:
        raise ValueError("Null byte in path")
    if _has_dangerous_unicode(user_input):
        raise ValueError("Zero-width or directional-override char in path")

    user_input = unicodedata.normalize("NFC", user_input)

    if "\n" in user_input or "\r" in user_input:
        raise ValueError("Newline in path input")

    if re.match(r"^[A-Za-z]:", user_input):
        raise ValueError("Absolute drive path not allowed")

    # Defense-in-depth: reject any literal `..` segment in raw input. Even
    # when Path.resolve()+is_relative_to() catches actual traversal, an
    # input that asks to go up is suspicious enough to refuse.
    parts = re.split(r"[\/]+", user_input)
    if any(part == ".." for part in parts):
        raise ValueError(f"Path contains traversal segment: {user_input!r}")

    # Reject percent-encoded characters: callers pass raw filesystem paths,
    # never URLs. `%2e%2e%2f` is the canonical URL-encoded `../`.
    if "%" in user_input:
        raise ValueError("Percent-encoded sequences not allowed in path input")

    # Reject NTFS Alternate Data Streams (a colon in ANY component) and Windows
    # reserved device names in ANY component — mirror safe_filename. The leading
    # drive check above only catches `C:` at position 0; `file.txt:secret` (ADS)
    # or a nested `sub/NUL` would otherwise pass is_relative_to containment.
    for comp in re.split(r"[\\/]+", user_input):
        if not comp or comp == ".":
            continue
        if ":" in comp:
            raise ValueError(
                f"Colon in path component (NTFS Alternate Data Stream): {comp!r}"
            )
        if _WINDOWS_RESERVED_RE.match(comp):
            raise ValueError(f"Reserved Windows device name in path: {comp!r}")

    base_path = Path(base).resolve()
    candidate = (base_path / user_input).resolve()

    if not candidate.is_relative_to(base_path):
        raise ValueError(f"Path traversal detected: {user_input!r}")

    real = Path(os.path.realpath(str(candidate)))
    if not real.is_relative_to(base_path):
        raise ValueError(f"Junction/symlink escape detected: {user_input!r}")

    return candidate
