"""Hardened upload helper (Phase 01 Cycle 7).

`save_upload_safely(upload, dest_dir)` does, in order:

  1. Validate `upload.filename` via `safe_filename`.
  2. Reject extensions outside ALLOWED_EXTENSIONS.
  3. Refuse if pre-parsed Content-Length exceeds MAX_UPLOAD_BYTES.
  4. Resolve dest path with `safe_join`.
  5. Atomic create with O_CREAT|O_EXCL -- TOCTOU-safe.
  6. Stream chunks; abort with 413 if running byte count exceeds cap.
  7. Sniff first 8 bytes; reject PE/ELF/Mach-O magic.

Both /upload and /kbs/{kb}/upload MUST call this helper.
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import HTTPException, UploadFile

from core.path_safety import safe_filename, safe_join

ALLOWED_EXTENSIONS: frozenset = frozenset({".pdf", ".docx", ".txt", ".md"})
MAX_UPLOAD_BYTES: int = 50 * 1024 * 1024  # 50 MiB

_BINARY_SIGNATURES: tuple = (
    b"MZ",
    bytes.fromhex("7f454c46"),  # ELF
    bytes.fromhex("cafebabe"),  # Mach-O fat
    bytes.fromhex("feedface"),  # Mach-O 32-bit
    bytes.fromhex("feedfacf"),  # Mach-O 64-bit
    bytes.fromhex("cffaedfe"),  # Mach-O 64-bit reverse
)


def _content_length(upload: UploadFile) -> int:
    try:
        raw = upload.headers.get("content-length") if upload.headers else None
    except AttributeError:
        return 0
    if not raw:
        return 0
    try:
        return int(raw)
    except (TypeError, ValueError):
        return 0


def save_upload_safely(upload: UploadFile, dest_dir: Path) -> Path:
    """Validate and persist `upload` under `dest_dir`. Returns saved path."""
    raw_name = upload.filename or ""
    try:
        name = safe_filename(raw_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid filename: {e}")

    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        allowed = sorted(ALLOWED_EXTENSIONS)
        raise HTTPException(
            status_code=400,
            detail=f"Extension {suffix!r} not allowed (allowed: {allowed})",
        )

    declared_size = _content_length(upload)
    if declared_size and declared_size > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large (max {MAX_UPLOAD_BYTES} bytes)",
        )

    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    try:
        dest_path = safe_join(dest_dir, name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid path: {e}")

    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(str(dest_path), flags, 0o600)
    except FileExistsError:
        raise HTTPException(status_code=409, detail="File already exists")
    except OSError as e:
        raise HTTPException(status_code=400, detail=f"Cannot create file: {e}")

    written = 0
    head = b""
    try:
        with os.fdopen(fd, "wb") as f:
            while True:
                chunk = upload.file.read(64 * 1024)
                if not chunk:
                    break
                if not head:
                    head = chunk[:8]
                    if any(head.startswith(sig) for sig in _BINARY_SIGNATURES):
                        raise HTTPException(
                            status_code=400,
                            detail="File appears to be an executable binary",
                        )
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds size cap during read (max {MAX_UPLOAD_BYTES} bytes)",
                    )
                f.write(chunk)
    except HTTPException:
        try:
            dest_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    except Exception:
        try:
            dest_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    return dest_path
