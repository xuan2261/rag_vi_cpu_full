"""Phase 1 — KB Auto-Routing: DescriptorBuilder utility tests.

Tests written first (TDD); implementation in core/kb_descriptor.py follows.

Plan: plans/260519-2145-kb-auto-routing/phase-01-descriptor-schema.md
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest


def _make_metadata(**overrides):
    from core.kb_pkg.models import KBMetadata

    base = dict(
        name="kb_x",
        display_name="Knowledge Base X",
        description="Mô tả KB X cho mục đích test",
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


class TestComputeDescriptorText:
    def test_compute_descriptor_text_concatenates_fields(self):
        from core.kb_descriptor import DescriptorBuilder

        md = _make_metadata(
            display_name="Quy chế đào tạo",
            description="Quy định tuyển sinh, học phần, thi cử",
            sample_queries=["Quy chế thi cử như thế nào?", "Cách xét tốt nghiệp?"],
            tags=["đào tạo", "thi cử"],
        )
        text = DescriptorBuilder.compute_descriptor_text(md)
        assert "Quy chế đào tạo" in text
        assert "tuyển sinh" in text
        assert "Quy chế thi cử như thế nào?" in text
        assert "Cách xét tốt nghiệp?" in text
        assert "đào tạo" in text
        assert "thi cử" in text

    def test_compute_descriptor_text_handles_empty_fields(self):
        from core.kb_descriptor import DescriptorBuilder

        md = _make_metadata(display_name="X", description="", sample_queries=[], tags=[])
        text = DescriptorBuilder.compute_descriptor_text(md)
        # Display name always present
        assert "X" in text
        # Should not raise on empty fields
        assert isinstance(text, str)


class TestValidateDescriptor:
    def test_validate_descriptor_flags_missing_samples(self):
        from core.kb_descriptor import DescriptorBuilder

        md = _make_metadata(sample_queries=[], description="non-empty desc")
        ok, errors = DescriptorBuilder.validate_descriptor(md)
        assert ok is False
        assert any("sample" in e.lower() for e in errors)

    def test_validate_descriptor_flags_insufficient_samples(self):
        from core.kb_descriptor import DescriptorBuilder

        md = _make_metadata(
            sample_queries=[f"q{i}" for i in range(7)],
            description="non-empty desc",
        )
        ok, errors = DescriptorBuilder.validate_descriptor(md)
        assert ok is False
        # Error mentions the minimum
        assert any("8" in e for e in errors)

    def test_validate_descriptor_flags_missing_description(self):
        from core.kb_descriptor import DescriptorBuilder

        md = _make_metadata(
            sample_queries=[f"q{i}" for i in range(8)],
            description="",
        )
        ok, errors = DescriptorBuilder.validate_descriptor(md)
        assert ok is False
        assert any("description" in e.lower() for e in errors)

    def test_validate_descriptor_passes_when_complete(self):
        from core.kb_descriptor import DescriptorBuilder

        md = _make_metadata(
            sample_queries=[f"câu hỏi {i}" for i in range(8)],
            description="Đủ description",
            tags=["alpha"],
        )
        ok, errors = DescriptorBuilder.validate_descriptor(md)
        assert ok is True
        assert errors == []


class TestComputeEmbeddingModelHash:
    def test_compute_embedding_model_hash_stable_across_runs(self, tmp_path):
        from core.kb_descriptor import DescriptorBuilder

        model_file = tmp_path / "fake_model.bin"
        model_file.write_bytes(b"fake-model-bytes-for-hashing")

        h1 = DescriptorBuilder.compute_embedding_model_hash(str(model_file))
        h2 = DescriptorBuilder.compute_embedding_model_hash(str(model_file))
        assert h1 == h2
        assert h1 != "unknown"
        assert len(h1) > 0

    def test_compute_embedding_model_hash_differs_for_different_content(self, tmp_path):
        from core.kb_descriptor import DescriptorBuilder

        a = tmp_path / "a.bin"
        b = tmp_path / "b.bin"
        a.write_bytes(b"AAA")
        b.write_bytes(b"BBB")
        assert DescriptorBuilder.compute_embedding_model_hash(str(a)) != \
            DescriptorBuilder.compute_embedding_model_hash(str(b))

    def test_compute_embedding_model_hash_handles_missing_path(self):
        from core.kb_descriptor import DescriptorBuilder

        h = DescriptorBuilder.compute_embedding_model_hash("/nonexistent/path/to/model")
        assert h == "unknown"

    def test_compute_embedding_model_hash_handles_directory_with_config(self, tmp_path):
        from core.kb_descriptor import DescriptorBuilder

        model_dir = tmp_path / "model_dir"
        model_dir.mkdir()
        (model_dir / "config.json").write_text('{"hidden_size": 1024}', encoding="utf-8")
        h = DescriptorBuilder.compute_embedding_model_hash(str(model_dir))
        assert h != "unknown"
        assert len(h) > 0
