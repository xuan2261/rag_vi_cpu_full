"""Phase 04 M8 — safe_join must reject NTFS Alternate Data Streams (a colon in
ANY path component, not just a leading drive) and Windows reserved device
names, mirroring the checks safe_filename already enforces. Legit nested paths
must still resolve (regression guard for the dropped safe_filename wrap).
"""
from __future__ import annotations

import pytest

from core.path_safety import safe_join


class TestADSRejection:
    def test_rejects_alternate_data_stream(self, tmp_path):
        with pytest.raises(ValueError):
            safe_join(tmp_path, "file.txt:secret")

    def test_rejects_ads_in_nested_component(self, tmp_path):
        with pytest.raises(ValueError):
            safe_join(tmp_path, "sub/file.txt:secret")

    def test_rejects_ads_on_directory_component(self, tmp_path):
        with pytest.raises(ValueError):
            safe_join(tmp_path, "dir:stream/file.txt")


class TestReservedDeviceNames:
    @pytest.mark.parametrize("name", ["CON", "NUL", "con.txt", "COM1", "lpt9.dat", "PRN"])
    def test_rejects_reserved_device_name(self, tmp_path, name):
        with pytest.raises(ValueError):
            safe_join(tmp_path, name)

    def test_rejects_reserved_device_in_nested_component(self, tmp_path):
        with pytest.raises(ValueError):
            safe_join(tmp_path, "sub/NUL")


class TestLegitPathsStillResolve:
    def test_allows_legit_nested_path(self, tmp_path):
        # Regression guard: the dropped safe_filename wrap would have destroyed
        # the directory component. safe_join must still resolve nested paths.
        result = safe_join(tmp_path, "subdir/file.txt")
        assert result.is_relative_to(tmp_path)
        assert result.name == "file.txt"

    def test_allows_simple_filename(self, tmp_path):
        result = safe_join(tmp_path, "doc.txt")
        assert result.name == "doc.txt"
