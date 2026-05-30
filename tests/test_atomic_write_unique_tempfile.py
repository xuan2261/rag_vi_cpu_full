"""Phase 05 M12 — _write_text_atomic must use a unique temp file (mkstemp) so
two threads writing the SAME target path do not clobber each other's temp file.
The fix is in-place: no caller change, no leftover .tmp.
"""
from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from core.atomic_write import _write_text_atomic


class TestUniqueTempfile:
    def test_concurrent_writes_same_path_no_clobber(self, tmp_path):
        target = tmp_path / "config.json"
        barrier = threading.Barrier(6)
        errors = []

        def writer(idx):
            barrier.wait()
            try:
                _write_text_atomic(target, json.dumps({"writer": idx}))
            except Exception as e:  # pragma: no cover
                errors.append(e)

        with ThreadPoolExecutor(max_workers=6) as ex:
            for f in [ex.submit(writer, i) for i in range(6)]:
                f.result()

        assert not errors, f"concurrent atomic writes raised: {errors[:3]}"
        # Final file must be valid JSON written by exactly one writer.
        data = json.loads(target.read_text(encoding="utf-8"))
        assert "writer" in data
        # No leftover temp files in the directory.
        leftovers = [p for p in tmp_path.iterdir() if p.name != "config.json"]
        assert not leftovers, f"leftover temp files: {leftovers}"

    def test_simple_write_roundtrip(self, tmp_path):
        target = tmp_path / "x.json"
        _write_text_atomic(target, '{"ok": true}')
        assert json.loads(target.read_text(encoding="utf-8")) == {"ok": True}
