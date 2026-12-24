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
import zipfile
from pathlib import Path

import pypdf
from fastapi import HTTPException, UploadFile

from core.path_safety import safe_filename, safe_join
from core.rag_logger import rag_logger

ALLOWED_EXTENSIONS: frozenset = frozenset({".pdf", ".docx", ".txt", ".md"})
MAX_UPLOAD_BYTES: int = 50 * 1024 * 1024  # 50 MiB

# Structural validation limits
MAX_ENTRY_SIZE = 50 * 1024 * 1024       # 50 MB
MAX_TOTAL_SIZE = 64 * 1024 * 1024       # 64 MB (8 GB RAM Windows LAN)
MAX_ZIP_ENTRIES = 1000                  # Zip entry count cap
MAX_RATIO = 100                         # 100x
MAX_PDF_PAGES = 2000                    # VN legal corpus page cap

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


def _validate_zip_structure(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as zf:
            infolist = zf.infolist()
            if len(infolist) > MAX_ZIP_ENTRIES:
                rag_logger.error(
                    "UPLOAD_SAFETY",
                    f"Zip entry count exceeds limit: filename={path.name}, entries={len(infolist)}"
                )
                raise ValueError("Zip entry count exceeds limit")

            total_uncompressed = 0
            for info in infolist:
                if info.file_size > MAX_ENTRY_SIZE:
                    rag_logger.error(
                        "UPLOAD_SAFETY",
                        f"Zip entry too large: filename={path.name}, entry={info.filename}, size={info.file_size}"
                    )
                    raise ValueError("Zip entry too large")

                if info.file_size > 0 and info.compress_size == 0:
                    rag_logger.error(
                        "UPLOAD_SAFETY",
                        f"Zip entry has zero compressed size: filename={path.name}, entry={info.filename}"
                    )
                    raise ValueError("Zip entry has invalid compressed size")

                if info.file_size and info.compress_size:
                    ratio = info.file_size / info.compress_size
                    if ratio > MAX_RATIO:
                        rag_logger.error(
                            "UPLOAD_SAFETY",
                            f"Zip compression ratio too high: filename={path.name}, entry={info.filename}, ratio={ratio:.2f}"
                        )
                        raise ValueError("Zip compression ratio too high")

                # Stream decompression in 64 KB chunks to defeat spoofed headers.
                entry_actual = 0
                if not info.is_dir():
                    with zf.open(info, "r") as member:
                        while True:
                            chunk = member.read(64 * 1024)
                            if not chunk:
                                break
                            entry_actual += len(chunk)
                            if entry_actual > MAX_ENTRY_SIZE:
                                rag_logger.error(
                                    "UPLOAD_SAFETY",
                                    f"Zip entry real size too large: filename={path.name}, entry={info.filename}, size={entry_actual}"
                                )
                                raise ValueError("Zip entry too large")
                            if total_uncompressed + entry_actual > MAX_TOTAL_SIZE:
                                rag_logger.error(
                                    "UPLOAD_SAFETY",
                                    f"Zip total uncompressed size too large: filename={path.name}, total={total_uncompressed + entry_actual}"
                                )
                                raise ValueError("Zip total uncompressed size too large")

                total_uncompressed += max(info.file_size, entry_actual)
                if total_uncompressed > MAX_TOTAL_SIZE:
                    rag_logger.error(
                        "UPLOAD_SAFETY",
                        f"Zip total uncompressed size too large: filename={path.name}, total={total_uncompressed}"
                    )
                    raise ValueError("Zip total uncompressed size too large")
    except Exception as e:
        if not isinstance(e, ValueError):
            rag_logger.error("UPLOAD_SAFETY", f"Bad zip structure: filename={path.name}, error={e}")
            raise ValueError("Invalid zip structure")
        raise


def _validate_pdf_structure(path: Path) -> None:
    try:
        reader = pypdf.PdfReader(str(path))
        num_pages = len(reader.pages)
        if num_pages > MAX_PDF_PAGES:
            rag_logger.error(
                "UPLOAD_SAFETY",
                f"PDF page count exceeds limit: filename={path.name}, pages={num_pages}"
            )
            raise ValueError("PDF page count exceeds limit")
    except Exception as e:
        if not isinstance(e, ValueError):
            rag_logger.error("UPLOAD_SAFETY", f"Bad PDF structure: filename={path.name}, error={e}")
            raise ValueError("Invalid PDF structure")
        raise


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
        # Do not echo the OSError text — it carries the absolute dest path.
        rag_logger.warning("UPLOAD", f"os.open failed: {e!r}")
        raise HTTPException(status_code=400, detail="Could not save upload")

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
        
        # New: structural-validation block runs AFTER fdopen() close, BEFORE return-success
        if suffix in {".docx", ".xlsx", ".pptx"}:
            _validate_zip_structure(dest_path)
        elif suffix == ".pdf":
            _validate_pdf_structure(dest_path)

    except HTTPException:
        try:
            dest_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    except Exception as e:
        try:
            dest_path.unlink(missing_ok=True)
        except OSError:
            pass
        if isinstance(e, ValueError):
            raise HTTPException(status_code=400, detail="Invalid file structure")
        raise

    return dest_path
