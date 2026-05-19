"""Phase 1 — KB Auto-Routing: descriptor schema tests.

Tests for KBMetadata extension (5 new descriptor fields) + KBCrudMixin
descriptor CRUD methods. Tests are written first (TDD); implementation follows.

Plan: plans/260519-2145-kb-auto-routing/phase-01-descriptor-schema.md
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest


def _make_metadata(**overrides):
    """Build a baseline KBMetadata with required fields filled."""
    from core.kb_pkg.models import KBMetadata

    base = dict(
        name="kb_x",
        display_name="KB X",
        description="desc",
        created_at=datetime.now().isoformat(),
        updated_at=datetime.now().isoformat(),
        embedding_model_name="bge-m3",
        embedding_model_path="/models/bge-m3",
        embedding_model_hash="abc123",
        embedding_dimension=1024,
        total_documents=0,
        total_chunks=0,
        total_size_bytes=0,
    )
    base.update(overrides)
    return KBMetadata(**base)


class TestKBMetadataDescriptorFields:
    def test_metadata_has_descriptor_fields_default_empty(self):
        md = _make_metadata()
        assert md.sample_queries == []
        assert md.tags == []
        assert md.descriptor_vector is None
        assert md.go_live is False
        assert md.last_descriptor_update is None

    def test_metadata_serialization_roundtrip_with_descriptor(self):
        from core.kb_pkg.models import KBMetadata

        md = _make_metadata(
            sample_queries=["q1", "q2"],
            tags=["alpha", "beta"],
            descriptor_vector=[0.1, 0.2, 0.3],
            go_live=True,
            last_descriptor_update="2026-05-19T12:00:00",
        )
        roundtrip = KBMetadata.from_dict(md.to_dict())
        assert roundtrip.sample_queries == ["q1", "q2"]
        assert roundtrip.tags == ["alpha", "beta"]
        assert roundtrip.descriptor_vector == [0.1, 0.2, 0.3]
        assert roundtrip.go_live is True
        assert roundtrip.last_descriptor_update == "2026-05-19T12:00:00"

    def test_legacy_metadata_loads_without_descriptor_fields(self):
        """Legacy kb_metadata.json (pre-Phase-1) must still deserialize."""
        from core.kb_pkg.models import KBMetadata

        legacy_dict = {
            "name": "legacy_kb",
            "display_name": "Legacy",
            "description": "old kb",
            "created_at": "2025-01-01T00:00:00",
            "updated_at": "2025-01-01T00:00:00",
            "embedding_model_name": "bge-m3",
            "embedding_model_path": "/m",
            "embedding_model_hash": "h",
            "embedding_dimension": 1024,
            "total_documents": 5,
            "total_chunks": 10,
            "total_size_bytes": 1024,
        }
        md = KBMetadata.from_dict(legacy_dict)
        assert md.sample_queries == []
        assert md.tags == []
        assert md.descriptor_vector is None
        assert md.go_live is False
        assert md.last_descriptor_update is None

    def test_go_live_validation_requires_min_8_samples(self):
        md = _make_metadata()
        assert md.can_go_live() is False
        md.sample_queries = [f"q{i}" for i in range(7)]
        assert md.can_go_live() is False
        md.sample_queries = [f"q{i}" for i in range(8)]
        assert md.can_go_live() is True
        md.sample_queries = [f"q{i}" for i in range(15)]
        assert md.can_go_live() is True


@pytest.fixture
def kb_manager(tmp_path):
    """Fresh KBManager with one KB seeded."""
    from core.kb_pkg.crud import KBCrudMixin
    from core.kb_pkg.descriptor_crud import KBDescriptorCrudMixin
    from core.kb_pkg.manager_core import KBManagerBase

    class _Mgr(KBCrudMixin, KBDescriptorCrudMixin, KBManagerBase):
        pass

    mgr = _Mgr(
        root_dir=tmp_path,
        data_dir=tmp_path / "data",
        index_dir=tmp_path / "index",
    )
    assert mgr.create_kb("kb_seeded", display_name="Seeded", description="seed kb")
    return mgr


class TestKBCrudDescriptorMethods:
    def test_set_sample_queries_persists(self, kb_manager):
        samples = [f"cau hoi {i}" for i in range(8)]
        assert kb_manager.set_sample_queries("kb_seeded", samples) is True
        descriptor = kb_manager.get_descriptor("kb_seeded")
        assert descriptor["sample_queries"] == samples

    def test_set_descriptor_vector_persists(self, kb_manager):
        vec = [0.1, 0.2, 0.3, 0.4]
        assert kb_manager.set_descriptor_vector("kb_seeded", vec) is True
        descriptor = kb_manager.get_descriptor("kb_seeded")
        assert descriptor["descriptor_vector"] == vec

    def test_set_go_live_rejects_when_samples_insufficient(self, kb_manager):
        assert kb_manager.set_go_live("kb_seeded", True) is False
        descriptor = kb_manager.get_descriptor("kb_seeded")
        assert descriptor["go_live"] is False

        kb_manager.set_sample_queries("kb_seeded", [f"q{i}" for i in range(7)])
        assert kb_manager.set_go_live("kb_seeded", True) is False

        kb_manager.set_sample_queries("kb_seeded", [f"q{i}" for i in range(8)])
        assert kb_manager.set_go_live("kb_seeded", True) is True
        assert kb_manager.get_descriptor("kb_seeded")["go_live"] is True

        assert kb_manager.set_go_live("kb_seeded", False) is True
        assert kb_manager.get_descriptor("kb_seeded")["go_live"] is False

    def test_get_descriptor_returns_full_object(self, kb_manager):
        kb_manager.set_sample_queries("kb_seeded", [f"q{i}" for i in range(8)])
        kb_manager.set_descriptor_vector("kb_seeded", [0.5, 0.5])
        kb_manager.set_go_live("kb_seeded", True)

        descriptor = kb_manager.get_descriptor("kb_seeded")
        assert descriptor is not None
        assert set(descriptor.keys()) >= {
            "sample_queries",
            "tags",
            "descriptor_vector",
            "go_live",
            "last_descriptor_update",
            "embedding_model_hash",
        }
        assert descriptor["go_live"] is True
        assert descriptor["last_descriptor_update"] is not None

    def test_get_descriptor_unknown_kb_returns_none(self, kb_manager):
        assert kb_manager.get_descriptor("nonexistent_kb") is None

    def test_set_sample_queries_unknown_kb_returns_false(self, kb_manager):
        assert kb_manager.set_sample_queries("nonexistent_kb", ["q"]) is False

    def test_set_sample_queries_updates_last_descriptor_update(self, kb_manager):
        kb_manager.set_sample_queries("kb_seeded", [f"q{i}" for i in range(8)])
        descriptor = kb_manager.get_descriptor("kb_seeded")
        assert descriptor["last_descriptor_update"] is not None
        datetime.fromisoformat(descriptor["last_descriptor_update"])

    def test_descriptor_persists_to_kb_metadata_json(self, kb_manager, tmp_path):
        """Descriptor data lands in kb_metadata.json (not a new file)."""
        kb_manager.set_sample_queries("kb_seeded", [f"q{i}" for i in range(8)])
        kb_manager.set_descriptor_vector("kb_seeded", [0.1, 0.2])
        kb_manager.set_go_live("kb_seeded", True)

        kb_metadata_path = tmp_path / "index" / "kb_seeded" / "kb_metadata.json"
        assert kb_metadata_path.exists()
        data = json.loads(kb_metadata_path.read_text(encoding="utf-8"))
        assert data["sample_queries"] == [f"q{i}" for i in range(8)]
        assert data["descriptor_vector"] == [0.1, 0.2]
        assert data["go_live"] is True
