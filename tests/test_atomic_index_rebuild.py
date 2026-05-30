"""Phase 08 (F1) — build_index_for_kb must be ATOMIC: write new FAISS/metadata/
bm25 to temp files, then swap them in together. A failure mid-rebuild must
leave the PREVIOUS index fully intact (no partial state) so backgrounding can't
turn a visible 500 into silent index corruption.

faiss is not installed in CI; stub it (mirrors other index_and_run tests) but
give write_index a real byte-writing side effect so we can assert preservation.
"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

# Stub faiss before importing index_and_run (not installed in this env).
sys.modules.setdefault("faiss", MagicMock())

import index_and_run as iar  # noqa: E402


def _fake_write_index(index, path, *a, **k):
    Path(path).write_bytes(b"FAISS_INDEX_DATA_v1")


@pytest.fixture
def kb_env(tmp_path, monkeypatch):
    index_dir = tmp_path / "index"
    index_dir.mkdir()
    monkeypatch.setattr(iar, "INDEX_DIR", index_dir)
    monkeypatch.setattr(iar, "kb_manager", None)

    docs = [{"path": str(tmp_path / "doc.txt"), "text": "Điều 1. Quy định chung. " * 5}]
    monkeypatch.setattr(iar, "load_docs_for_kb", lambda kb: docs)

    class _FakeEmb:
        def encode(self, texts, **kw):
            return np.ones((len(texts), 8), dtype="float32")

    monkeypatch.setattr(iar, "load_emb", lambda *a, **k: _FakeEmb())
    monkeypatch.setattr(iar, "get_current_emb_path", lambda: "fake-emb")

    # Real byte-writing write_index + a harmless index object.
    monkeypatch.setattr(iar.faiss, "write_index", _fake_write_index)
    monkeypatch.setattr(iar.faiss, "IndexFlatIP", lambda dim: MagicMock())
    return iar, index_dir


def _no_leftover_tmps(index_dir):
    return [p for p in index_dir.rglob("*.tmp*")]


class TestAtomicRebuild:
    def test_successful_rebuild_swaps_atomically(self, kb_env):
        iar_mod, index_dir = kb_env
        n = iar_mod.build_index_for_kb("default")
        assert n > 0
        fi, mj, bm = iar_mod.kb_paths("default")
        assert fi.exists() and mj.exists()
        assert fi.read_bytes() == b"FAISS_INDEX_DATA_v1"
        assert not _no_leftover_tmps(index_dir)

    def test_failed_rebuild_preserves_previous_index(self, kb_env, monkeypatch):
        iar_mod, index_dir = kb_env
        # Good build → known-good artifacts.
        iar_mod.build_index_for_kb("default")
        fi, mj, bm = iar_mod.kb_paths("default")
        good_faiss = fi.read_bytes()
        good_meta = mj.read_text(encoding="utf-8")

        # Force a failure DURING the rebuild's write phase.
        def _boom(index, path, *a, **k):
            raise RuntimeError("simulated disk failure mid-rebuild")

        monkeypatch.setattr(iar_mod.faiss, "write_index", _boom)

        with pytest.raises(Exception):
            iar_mod.build_index_for_kb("default")

        # Previous index fully intact — no partial overwrite, no leftover tmp.
        assert fi.read_bytes() == good_faiss, "FAISS index was partially overwritten"
        assert mj.read_text(encoding="utf-8") == good_meta, "metadata was overwritten"
        assert not _no_leftover_tmps(index_dir), "leftover temp artifacts after failure"
