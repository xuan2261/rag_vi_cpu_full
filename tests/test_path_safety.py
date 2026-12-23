"""Phase 01 Cycle 2 — cross-platform path-traversal defense.

Covers basic traversal patterns. Windows-specific payloads (NTFS ADS,
reserved names, UNC, RTL override) live in test_path_safety_windows.py.
"""
import pytest


PATH_TRAVERSAL_PAYLOADS = [
    "../etc/passwd",
    "../../../../windows/system32/config/sam",
    "data/../models/evil.gguf",
    "kb_with_\x00_null",
    "kb-with-\nnewline",
    "/var/lib/secrets/key",
    "%2e%2e%2fetc%2fpasswd",   # URL-encoded .. -- safe_join sees raw text
]


class TestSafeJoin:
    @pytest.mark.parametrize("payload", PATH_TRAVERSAL_PAYLOADS)
    def test_rejects_traversal(self, tmp_path, payload):
        from core.path_safety import safe_join
        with pytest.raises(ValueError):
            safe_join(tmp_path, payload)

    def test_accepts_relative(self, tmp_path):
        from core.path_safety import safe_join
        result = safe_join(tmp_path, "subdir/file.txt")
        assert result.is_relative_to(tmp_path.resolve())

    def test_accepts_simple_filename(self, tmp_path):
        from core.path_safety import safe_join
        result = safe_join(tmp_path, "doc.txt")
        assert result == tmp_path.resolve() / "doc.txt"

    def test_rejects_unc_path(self, tmp_path):
        from core.path_safety import safe_join
        with pytest.raises(ValueError):
            safe_join(tmp_path, r"\\server\share\file")

    def test_rejects_unc_forward_slash(self, tmp_path):
        from core.path_safety import safe_join
        with pytest.raises(ValueError):
            safe_join(tmp_path, "//server/share/file")


class TestSafeFilename:
    def test_strips_path_components(self):
        from core.path_safety import safe_filename
        assert safe_filename("../etc/passwd") == "passwd"
        assert safe_filename(r"dir\sub\evil.exe") == "evil.exe"

    def test_rejects_null_byte(self):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError):
            safe_filename("kb\x00name.txt")

    def test_rejects_empty(self):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError):
            safe_filename("")

    def test_rejects_non_string(self):
        from core.path_safety import safe_filename
        with pytest.raises((ValueError, TypeError)):
            safe_filename(None)

    def test_accepts_ascii_alphanumeric(self):
        from core.path_safety import safe_filename
        assert safe_filename("doc_2024-v1.txt") == "doc_2024-v1.txt"

    def test_rejects_special_chars(self):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError):
            safe_filename("file<>name.txt")
        with pytest.raises(ValueError):
            safe_filename("file|pipe.txt")
