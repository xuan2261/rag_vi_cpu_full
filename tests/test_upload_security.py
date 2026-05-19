"""Cycle 7 — /upload hardening (Phase 01).

Closes:
  H5-sec — /upload writes any filename anywhere with no validation, size
           cap, MIME check, or TOCTOU protection.
  M5-sec — DRY: same upload helper must be shared with the KB upload
           endpoint to avoid drift.
"""
from __future__ import annotations

import io

import pytest


@pytest.fixture
def auth_post(auth_client_with_routers):
    def _post(path, filename, content, content_type="text/plain", **kw):
        files = {"file": (filename, io.BytesIO(content), content_type)}
        return auth_client_with_routers.post(path, files=files, **kw)
    return _post


class TestUploadFilenameValidation:
    def test_traversal_filename_rejected(self, auth_post):
        r = auth_post("/upload", "../etc/passwd", b"x")
        assert r.status_code == 400

    def test_null_byte_in_filename_rejected(self, auth_post):
        r = auth_post("/upload", "doc\x00.txt", b"x")
        assert r.status_code == 400

    def test_extension_allowlist(self, auth_post):
        r = auth_post("/upload", "evil.exe", b"MZ\x90\x00")
        assert r.status_code == 400

    def test_no_extension_rejected(self, auth_post):
        r = auth_post("/upload", "noextension", b"x")
        assert r.status_code == 400

    def test_allowed_extension_accepted(self, auth_post):
        r = auth_post("/upload", "doc.txt", b"hello world", "text/plain")
        assert r.status_code == 200


class TestUploadSizeCap:
    def test_size_cap_rejects_large_file(self, auth_post):
        from core.upload_safety import MAX_UPLOAD_BYTES
        oversized = b"x" * (MAX_UPLOAD_BYTES + 1)
        r = auth_post("/upload", "big.txt", oversized, "text/plain")
        assert r.status_code == 413


class TestUploadMimeSniff:
    def test_mime_sniff_rejects_disguised_pe(self, auth_post):
        r = auth_post("/upload", "doc.txt", b"MZ\x90\x00" + b"x" * 100, "text/plain")
        assert r.status_code == 400

    def test_mime_sniff_rejects_disguised_elf(self, auth_post):
        r = auth_post("/upload", "doc.txt", b"\x7fELF" + b"\x02\x01\x01" + b"x" * 100, "text/plain")
        assert r.status_code == 400


class TestUploadTOCTOU:
    def test_existing_file_not_overwritten(self, auth_post):
        """O_EXCL atomic create — existing file is NOT silently overwritten."""
        import os
        from pathlib import Path
        data_dir = Path(os.environ["DATA_DIR"])
        data_dir.mkdir(parents=True, exist_ok=True)
        dest = data_dir / "preexisting.txt"
        dest.write_text("ORIGINAL", encoding="utf-8")
        r = auth_post("/upload", "preexisting.txt", b"ATTACK", "text/plain")
        assert r.status_code in (400, 409)
        assert dest.read_text(encoding="utf-8") == "ORIGINAL"


class TestSharedHelper:
    def test_upload_helper_module_exists(self):
        from core import upload_safety
        assert hasattr(upload_safety, "save_upload_safely")
        assert hasattr(upload_safety, "MAX_UPLOAD_BYTES")
        assert hasattr(upload_safety, "ALLOWED_EXTENSIONS")

    def test_root_upload_uses_shared_helper(self):
        import inspect
        from core.app_factory import register_routers
        src = inspect.getsource(register_routers)
        assert "save_upload_safely" in src

    def test_kb_upload_uses_shared_helper(self):
        import inspect
        from routes import knowledge_base
        src = inspect.getsource(knowledge_base)
        assert "save_upload_safely" in src
