"""Phase 04 — kb_manager golden behaviour capture.

Pin observable CRUD behaviour before splitting kb_manager.py.
"""

from __future__ import annotations

import pytest


@pytest.fixture
def isolated_kb_manager(tmp_path):
    from core.kb_manager import KBManager

    return KBManager(
        root_dir=tmp_path,
        data_dir=tmp_path / "data",
        index_dir=tmp_path / "index",
    )


class TestKBManagerInit:
    def test_init_creates_directories(self, isolated_kb_manager, tmp_path):
        assert (tmp_path / "data").exists()
        assert (tmp_path / "index").exists()

    def test_default_kb_listing_returns_list(self, isolated_kb_manager):
        kbs = isolated_kb_manager.list_kbs()
        assert isinstance(kbs, list)


class TestKBManagerSingleton:
    def test_get_kb_manager_callable(self, tmp_path):
        from core.kb_manager import get_kb_manager

        kb = get_kb_manager(
            root_dir=tmp_path,
            data_dir=tmp_path / "data",
            index_dir=tmp_path / "index",
        )
        assert kb is not None


class TestMetadataDataclass:
    def test_kb_metadata_construction(self):
        from core.kb_manager import KBMetadata

        m = KBMetadata(
            name="testkb",
            display_name="Test KB",
            description="x",
            created_at="2026-05-19T00:00:00",
            updated_at="2026-05-19T00:00:00",
            embedding_model_name="bge",
            embedding_model_path="/models/bge",
            embedding_model_hash="abc",
            embedding_dimension=1024,
            total_documents=0,
            total_chunks=0,
            total_size_bytes=0,
        )
        assert m.name == "testkb"
        assert m.total_chunks == 0
        d = m.to_dict()
        assert d["name"] == "testkb"
