"""Phase 01 Cycle 2 -- Windows-specific path-traversal defense (H6-sec).

Cross-platform tests verify rejection logic without touching the FS;
Windows-only FS tests (junctions, real ADS) gated by sys.platform check.
"""
import sys

import pytest

WINDOWS_RESERVED = ["CON", "PRN", "AUX", "NUL", "COM1", "COM9", "LPT1", "LPT9"]
WINDOWS_FS_PAYLOADS = [
    ("default:secret", "NTFS ADS"),
    (r"\\?\C:\evil", "UNC long-path"),
    (r"\\server\share\file", "UNC remote"),
    ("default.", "trailing dot"),
    ("default ", "trailing space"),
    ("file‮evil.txt", "RTL override"),
    ("file​zero.txt", "ZWSP zero-width"),
]


class TestPathSafetyWindowsCrossPlatform:
    """Rejection logic tested on every platform (no FS interaction)."""

    @pytest.mark.parametrize("name", WINDOWS_RESERVED)
    def test_safe_filename_rejects_bare_reserved(self, name):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError, match="(?i)reserved"):
            safe_filename(name)

    @pytest.mark.parametrize("name", WINDOWS_RESERVED)
    def test_safe_filename_rejects_reserved_with_extension(self, name):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError, match="(?i)reserved"):
            safe_filename(name + ".txt")

    def test_safe_filename_rejects_reserved_lowercase(self):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError, match="(?i)reserved"):
            safe_filename("con.txt")

    @pytest.mark.parametrize("payload, desc", WINDOWS_FS_PAYLOADS)
    def test_safe_filename_rejects_windows_payloads(self, payload, desc):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError):
            safe_filename(payload)

    def test_safe_filename_rejects_trailing_dots(self):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError):
            safe_filename("default...")

    def test_safe_filename_rejects_colon(self):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError):
            safe_filename("a:b.txt")

    def test_safe_filename_normalizes_unicode_nfc(self):
        from core.path_safety import safe_filename
        # NFD: e + U+0301 (combining acute)
        nfd_name = "café.txt"
        # safe_filename should reject (combining mark not in ASCII allowlist)
        # OR normalize and accept the NFC form. Either is fine; just enforce
        # consistency by ensuring no combining mark survives.
        try:
            result = safe_filename(nfd_name)
            assert "́" not in result
        except ValueError:
            pass


@pytest.mark.windows_only
@pytest.mark.skipif(sys.platform != "win32", reason="Windows-only FS test")
class TestPathSafetyWindowsFS:
    def test_safe_join_rejects_unc_root(self, tmp_path):
        from core.path_safety import safe_join
        with pytest.raises(ValueError):
            safe_join(tmp_path, r"\\server\share")
