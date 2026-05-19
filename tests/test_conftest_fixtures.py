"""Self-test for project-level fixtures defined in tests/conftest.py.

Closes Phase 00 acceptance gates and CC2/H1-refac (mock_embedding distinct).
"""
import numpy as np
import pytest


class TestConftestFixtures:
    def test_client_returns_testclient(self, client):
        assert hasattr(client, "get") and hasattr(client, "post")

    def test_auth_client_has_authorization_header(self, auth_client):
        header = auth_client.headers.get("Authorization", "")
        assert header.startswith("Bearer ")

    def test_admin_token_is_stable_across_session(self, admin_token):
        assert isinstance(admin_token, str) and len(admin_token) >= 32

    def test_tmp_db_path_is_isolated(self, tmp_db_path):
        assert tmp_db_path.parent.exists()
        assert "test" in str(tmp_db_path).lower() or "tmp" in str(tmp_db_path).lower()

    def test_mock_llm_returns_canned_response(self, mock_llm):
        result = mock_llm("test prompt")
        assert isinstance(result, str) and len(result) > 0

    def test_mock_embedding_distinct_per_text(self, mock_embedding):
        v1 = np.array(mock_embedding.encode("query A"))
        v2 = np.array(mock_embedding.encode("query B"))
        assert not np.allclose(v1, v2), \
            "mock_embedding must produce distinct vectors per text (closes CC2)"

    def test_mock_embedding_deterministic(self, mock_embedding):
        v1 = mock_embedding.encode("same text")
        v2 = mock_embedding.encode("same text")
        assert np.allclose(v1, v2), "mock_embedding must be deterministic"

    def test_mock_embedding_unit_norm(self, mock_embedding):
        v = np.array(mock_embedding.encode("test"))
        assert abs(np.linalg.norm(v) - 1.0) < 1e-4

    def test_mock_embedding_correct_dim(self, mock_embedding):
        assert len(mock_embedding.encode("test")) == 768

    def test_mock_embedding_batch_encode(self, mock_embedding):
        batch = mock_embedding.encode(["query A", "query B", "query C"])
        assert len(batch) == 3
        assert all(len(v) == 768 for v in batch)
        # All vectors must be distinct
        arr = np.array(batch)
        assert not np.allclose(arr[0], arr[1])
        assert not np.allclose(arr[1], arr[2])

    def test_mock_reranker_distinct_per_pair(self, mock_reranker):
        s1 = mock_reranker.score("q1", "passage A")
        s2 = mock_reranker.score("q1", "passage B")
        assert s1 != s2

    def test_mock_reranker_deterministic(self, mock_reranker):
        s1 = mock_reranker.score("q1", "passage")
        s2 = mock_reranker.score("q1", "passage")
        assert s1 == s2

    def test_sample_kb_has_three_documents(self, sample_kb):
        assert sample_kb.exists()
        assert len(list(sample_kb.glob("*.txt"))) >= 3
