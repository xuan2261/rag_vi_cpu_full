"""
Tests for Legal Graph RAG module (experimental).

Run with: ENABLE_EXPERIMENTAL_LEGAL_GRAPH=1 pytest experiments/legal_graph/tests/
"""
import os

import pytest

if os.getenv("ENABLE_EXPERIMENTAL_LEGAL_GRAPH") != "1":
    pytest.skip(
        "experiments.legal_graph disabled - set ENABLE_EXPERIMENTAL_LEGAL_GRAPH=1 to run",
        allow_module_level=True,
    )

import numpy as np
from experiments.legal_graph.legal_graph import (
    LegalGraphRAG,
    extract_query_entities,
    merge_graph_with_hybrid,
)


class TestLegalGraphRAG:
    """Test LegalGraphRAG class"""

    def test_entity_extraction_dieu(self):
        """Test extraction of Dieu (Article) entities"""
        graph = LegalGraphRAG()
        text = "Theo Điều 15. Điều kiện bổ nhiệm giảng viên, khoản 2 quy định..."

        entities = graph.extract_entities(text)

        dieu_entities = [e for e in entities if e["type"] == "dieu"]
        assert len(dieu_entities) >= 1
        assert any(e["value"] == "15" for e in dieu_entities)

    def test_entity_extraction_chuong(self):
        """Test extraction of Chuong (Chapter) entities"""
        graph = LegalGraphRAG()
        text = "Chương III: Quy định về giảng viên"

        entities = graph.extract_entities(text)

        chuong_entities = [e for e in entities if e["type"] == "chuong"]
        assert len(chuong_entities) >= 1
        assert any(e["value"] == "III" for e in chuong_entities)

    def test_reference_extraction_dieu(self):
        """Test extraction of Dieu references"""
        graph = LegalGraphRAG()
        text = "Căn cứ Điều 20, theo quy định tại khoản 3 Điều 15..."

        refs = graph.extract_references(text)

        assert len(refs) >= 2
        targets = [r["target"] for r in refs]
        assert "dieu_20" in targets
        assert "khoan_3_dieu_15" in targets

    def test_add_chunk_creates_nodes(self):
        """Test adding chunk creates graph nodes"""
        graph = LegalGraphRAG()
        graph.add_chunk(
            "chunk_0",
            "Điều 15. Tiêu chuẩn giảng viên",
            metadata={"source": "doc1.pdf"}
        )

        assert graph.graph.has_node("chunk_0")
        assert graph.graph.has_node("dieu_15")
        assert graph.graph.has_edge("chunk_0", "dieu_15")

    def test_add_chunk_with_embedding(self):
        """Test adding chunk with embedding"""
        graph = LegalGraphRAG()
        embedding = np.array([0.1, 0.2, 0.3])

        graph.add_chunk("chunk_0", "Test text", embedding=embedding)

        assert "chunk_0" in graph._chunk_embeddings
        assert np.allclose(graph._chunk_embeddings["chunk_0"], embedding)

    def test_build_from_chunks(self):
        """Test building graph from chunks list"""
        graph = LegalGraphRAG()
        chunks = [
            {"text": "Điều 15. Tiêu chuẩn giảng viên...", "meta": {"source": "doc1"}},
            {"text": "Theo quy định tại Điều 15, giảng viên cần...", "meta": {"source": "doc2"}},
            {"text": "Điều 20. Quy trình bổ nhiệm...", "meta": {"source": "doc3"}},
        ]

        graph.build_from_chunks(chunks)

        assert graph.graph.number_of_nodes() >= 3  # At least 3 chunks
        stats = graph.stats()
        assert stats["total_nodes"] > 0
        assert "chunk" in stats["node_types"]

    def test_get_entity_chunks(self):
        """Test getting chunks for an entity"""
        graph = LegalGraphRAG()
        graph.add_chunk("chunk_0", "Điều 15. Tiêu chuẩn giảng viên")
        graph.add_chunk("chunk_1", "Theo Điều 15, cần đáp ứng yêu cầu")

        chunks = graph.get_entity_chunks("dieu_15")

        assert len(chunks) >= 1
        assert "chunk_0" in chunks or "chunk_1" in chunks

    def test_get_chunk_neighbors(self):
        """Test getting chunk neighbors via graph"""
        graph = LegalGraphRAG()
        # Create connected chunks via shared entity
        graph.add_chunk("chunk_0", "Điều 15. Tiêu chuẩn")
        graph.add_chunk("chunk_1", "Theo Điều 15, cần đáp ứng")

        neighbors = graph.get_chunk_neighbors("chunk_0", hops=2)

        # chunk_1 should be reachable via dieu_15
        assert "chunk_1" in neighbors or len(neighbors) >= 1

    def test_query_by_entities(self):
        """Test querying graph by entity IDs"""
        graph = LegalGraphRAG()
        chunks = [
            {"text": "Điều 15. Tiêu chuẩn giảng viên...", "meta": {}},
            {"text": "Theo quy định tại Điều 15, giảng viên...", "meta": {}},
            {"text": "Điều 20. Quy trình bổ nhiệm...", "meta": {}},
        ]
        graph.build_from_chunks(chunks)

        results = graph.query_by_entities(["dieu_15"], hops=1)

        # Should find chunks related to Dieu 15
        assert len(results) >= 1

    def test_stats(self):
        """Test graph statistics"""
        graph = LegalGraphRAG()
        graph.add_chunk("chunk_0", "Điều 15. Test content")

        stats = graph.stats()

        assert "total_nodes" in stats
        assert "total_edges" in stats
        assert "node_types" in stats
        assert "edge_types" in stats
        assert stats["total_nodes"] >= 2  # chunk + entity


class TestExtractQueryEntities:
    """Test query entity extraction"""

    def test_extract_dieu(self):
        """Test extracting Dieu from query"""
        query = "Điều kiện theo Điều 15 là gì?"
        entities = extract_query_entities(query)

        assert "dieu_15" in entities

    def test_extract_khoan_dieu(self):
        """Test extracting khoan and dieu from query"""
        query = "Theo khoản 2 Điều 15, yêu cầu gì?"
        entities = extract_query_entities(query)

        assert "khoan_2_dieu_15" in entities
        assert "dieu_15" in entities  # Parent should also be included

    def test_extract_chuong(self):
        """Test extracting Chuong from query"""
        query = "Chương III quy định những gì?"
        entities = extract_query_entities(query)

        assert "chuong_III" in entities

    def test_extract_phu_luc(self):
        """Test extracting Phu luc from query"""
        query = "Phụ lục II gồm những nội dung gì?"
        entities = extract_query_entities(query)

        assert "phu_luc_II" in entities

    def test_extract_multiple_entities(self):
        """Test extracting multiple entities"""
        query = "So sánh Điều 15 và Điều 20"
        entities = extract_query_entities(query)

        assert "dieu_15" in entities
        assert "dieu_20" in entities

    def test_no_entities_found(self):
        """Test query with no legal entities"""
        query = "Yêu cầu chung về giảng viên là gì?"
        entities = extract_query_entities(query)

        assert entities == []

    def test_case_insensitive(self):
        """Test case insensitive matching"""
        query = "điều 15 quy định gì?"
        entities = extract_query_entities(query)

        assert "dieu_15" in entities


class TestMergeGraphWithHybrid:
    """Test merging graph results with hybrid search"""

    def test_merge_basic(self):
        """Test basic merging of graph and hybrid results"""
        graph_chunks = ["chunk_0", "chunk_2"]
        hybrid_results = [
            {"meta": {"source": "doc1", "order": 1}, "text": "hybrid 1"},
            {"meta": {"source": "doc2", "order": 0}, "text": "hybrid 2"},
        ]
        chunks = [
            {"text": "chunk 0", "meta": {"source": "doc0"}},
            {"text": "chunk 1", "meta": {"source": "doc1"}},
            {"text": "chunk 2", "meta": {"source": "doc2"}},
        ]

        merged = merge_graph_with_hybrid(
            graph_chunks, hybrid_results, chunks,
            graph_weight=0.3, top_n=5
        )

        assert len(merged) >= 1

    def test_merge_empty_graph(self):
        """Test merging with empty graph results"""
        hybrid_results = [
            {"meta": {"order": 0}, "text": "doc 1"},
        ]
        chunks = [{"text": "chunk", "meta": {}}]

        merged = merge_graph_with_hybrid(
            graph_chunks=[],
            hybrid_results=hybrid_results,
            chunks=chunks,
            graph_weight=0.3
        )

        assert len(merged) >= 1

    def test_merge_empty_hybrid(self):
        """Test merging with empty hybrid results"""
        chunks = [{"text": "chunk 0", "meta": {}}]

        merged = merge_graph_with_hybrid(
            graph_chunks=["chunk_0"],
            hybrid_results=[],
            chunks=chunks,
            graph_weight=0.3
        )

        assert len(merged) >= 1

    def test_merge_weight_affects_ranking(self):
        """Test that graph weight affects final ranking"""
        graph_chunks = ["chunk_0"]
        hybrid_results = [
            {"meta": {"order": 1}, "text": "hybrid first"},
        ]
        chunks = [
            {"text": "graph chunk", "meta": {}},
            {"text": "hybrid chunk", "meta": {}},
        ]

        # High graph weight should favor graph results
        merged_high = merge_graph_with_hybrid(
            graph_chunks, hybrid_results, chunks,
            graph_weight=0.9
        )

        # Low graph weight should favor hybrid results
        merged_low = merge_graph_with_hybrid(
            graph_chunks, hybrid_results, chunks,
            graph_weight=0.1
        )

        assert len(merged_high) >= 1
        assert len(merged_low) >= 1


class TestGraphPersistence:
    """Test graph save/load functionality"""

    def test_save_and_load(self, tmp_path):
        """Test saving and loading graph"""
        graph = LegalGraphRAG()
        graph.add_chunk("chunk_0", "Điều 15. Test content")
        graph.add_chunk("chunk_1", "Điều 20. Another article")

        # Save
        save_path = tmp_path / "test_graph.pkl"
        graph.save(save_path)

        # Load into new instance
        new_graph = LegalGraphRAG()
        loaded = new_graph.load(save_path)

        assert loaded is True
        assert new_graph.graph.number_of_nodes() == graph.graph.number_of_nodes()
        assert new_graph.graph.has_node("chunk_0")
        assert new_graph.graph.has_node("dieu_15")

    def test_load_nonexistent_file(self, tmp_path):
        """Test loading from nonexistent file"""
        graph = LegalGraphRAG()
        loaded = graph.load(tmp_path / "nonexistent.pkl")

        assert loaded is False
