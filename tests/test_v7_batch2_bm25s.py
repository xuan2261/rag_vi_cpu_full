"""Tests for Batch 2: pickle-free BM25S index, dual Vietnamese tokenization, and executor reuse."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from core import async_search
from core.bm25_index import BM25SIndex, bm25s_dir_for, is_bm25s_available, search_bm25
from core.text_pkg.basics import tokenize_vi, tokenize_vi_dual
from core.text_processing import tokenize_vi_dual as reexported_tokenize_vi_dual


def test_tokenize_vi_dual_preserves_accented_and_adds_folded():
    assert reexported_tokenize_vi_dual is tokenize_vi_dual
    assert tokenize_vi("đào tạo") == ["đào", "tạo"]

    dual = tokenize_vi_dual("Điều kiện đào tạo")
    assert "điều" in dual
    assert "dieu" in dual
    assert "kiện" in dual
    assert "kien" in dual
    assert "đào" in dual
    assert "dao" in dual
    assert "tạo" in dual
    assert "tao" in dual

    # Pure ASCII tokens are not duplicated.
    assert tokenize_vi_dual("abc 123") == ["abc", "123"]


def test_bm25s_dir_for_uses_bm25s_suffix(tmp_path):
    assert bm25s_dir_for(tmp_path / "bm25_default.pkl") == tmp_path / "bm25_default.bm25s"


def test_bm25s_roundtrip_zero_pickle_and_unaccented_vietnamese(tmp_path):
    assert is_bm25s_available() is True

    docs = [
        "Điều kiện thi lại tại Học viện Hải quân",
        "Quy định đào tạo sĩ quan chỉ huy",
        "Hướng dẫn quản lý tài liệu thư viện",
    ]
    idx = BM25SIndex.build(docs)
    save_dir = tmp_path / "bm25_test.bm25s"
    idx.save(save_dir)

    saved_files = [p.name for p in save_dir.iterdir()]
    assert not any(name.endswith(".pkl") or "pickle" in name.lower() for name in saved_files)
    assert "meta.json" in saved_files

    loaded = BM25SIndex.load(save_dir, mmap=True)
    assert loaded.num_docs == 3

    res_retake = loaded.search("dieu kien thi lai hoc vien hai quan", top_k=5)
    assert 0 in res_retake
    assert max(res_retake, key=res_retake.get) == 0

    res_training = loaded.search("dao tao", top_k=5)
    assert 1 in res_training
    assert max(res_training, key=res_training.get) == 1


def test_bm25s_k_gt_num_docs_and_empty_cases(tmp_path):
    docs = [
        "Điều kiện thi lại",
        "",
        "Quy định đào tạo",
    ]
    idx = BM25SIndex.build(docs)

    # k > num_docs must be clamped and must not raise ValueError.
    res = idx.search("dieu kien", top_k=50)
    assert 0 in res
    assert idx.search("", top_k=10) == {}
    assert idx.search("   ", top_k=10) == {}
    assert idx.search("dieu kien", top_k=0) == {}

    # Empty corpus roundtrip.
    empty_idx = BM25SIndex.build([])
    empty_dir = tmp_path / "empty.bm25s"
    empty_idx.save(empty_dir)
    loaded_empty = BM25SIndex.load(empty_dir, mmap=True)
    assert loaded_empty.num_docs == 0
    assert loaded_empty.search("dieu kien", top_k=10) == {}

    # Corpus with only empty/punctuation docs.
    blank_idx = BM25SIndex.build(["", "   ", "!!!"])
    blank_dir = tmp_path / "blank.bm25s"
    blank_idx.save(blank_dir)
    loaded_blank = BM25SIndex.load(blank_dir, mmap=True)
    assert loaded_blank.num_docs == 3
    assert loaded_blank.search("dieu kien", top_k=10) == {}


def test_search_bm25_supports_bm25s_and_legacy_get_scores():
    docs = [
        "Điều kiện thi lại tại Học viện Hải quân",
        "Quy định đào tạo sĩ quan",
        "Thủ tục nghỉ phép năm",
    ]
    bm25s_idx = BM25SIndex.build(docs)
    s_res = search_bm25(bm25s_idx, "thi lại", 10)
    assert 0 in s_res

    assert search_bm25(None, "thi lại", 10) == {}
    assert search_bm25(bm25s_idx, "thi lại", 0) == {}

    legacy = MagicMock(spec=["get_scores"])
    legacy.get_scores.return_value = np.array([2.5, 0.0, 1.2], dtype=np.float32)
    l_res = search_bm25(legacy, "thi lại", 10)
    assert set(l_res.keys()) == {0, 2}
    assert l_res[0] == pytest.approx(2.5)
    assert l_res[2] == pytest.approx(1.2)
    legacy.get_scores.assert_called_once_with(tokenize_vi("thi lại"))

    # Pool smaller than corpus size returns top effective_pool items.
    l_top1 = search_bm25(legacy, "thi lại", 1)
    assert l_top1 == {0: pytest.approx(2.5)}


def test_parallel_search_sync_reuses_module_executor():
    fake_index = MagicMock()
    fake_index.search.return_value = (
        np.array([[0.9, 0.4]], dtype=np.float32),
        np.array([[0, 2]], dtype=np.int64),
    )
    bm25_idx = BM25SIndex.build([
        "Điều kiện thi lại",
        "Quy định đào tạo",
        "Học viện Hải quân",
    ])
    q_emb = np.zeros((1, 4), dtype=np.float32)

    with patch.object(async_search, "ThreadPoolExecutor") as mock_executor_cls:
        f1, b1 = async_search.parallel_search_sync(fake_index, bm25_idx, q_emb, "dieu kien", 5)
        f2, b2 = async_search.parallel_search_sync(fake_index, bm25_idx, q_emb, "dao tao", 5)

        mock_executor_cls.assert_not_called()

    assert set(f1.keys()) == {0, 2}
    assert set(f2.keys()) == {0, 2}
    assert 0 in b1
    assert 1 in b2
