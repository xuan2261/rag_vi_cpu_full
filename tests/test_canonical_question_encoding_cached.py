"""Phase 07 M14 — canonical-question encodings must be computed once and cached
(keyed on CSV path+mtime), reused across requests on CPU. The query itself is
still encoded per call; only the canonical corpus is memoized.
"""
from __future__ import annotations

import numpy as np
import pytest


class _CountingEmbedder:
    def __init__(self):
        self.corpus_encode_calls = 0
        self.query_encode_calls = 0

    def encode(self, text, **kwargs):
        if isinstance(text, list) and len(text) > 1:
            # The canonical corpus (multiple questions).
            self.corpus_encode_calls += 1
            return np.eye(len(text), 8, dtype=np.float32)
        # A single-item query list.
        self.query_encode_calls += 1
        return np.ones((1, 8), dtype=np.float32)


@pytest.fixture
def canon_csv(tmp_path):
    csv_path = tmp_path / "canon_qa.csv"
    csv_path.write_text(
        "question,answer\n"
        "Học phí bao nhiêu?,Học phí là X\n"
        "Lịch thi khi nào?,Lịch thi là Y\n"
        "Đăng ký môn thế nào?,Đăng ký là Z\n",
        encoding="utf-8",
    )
    return csv_path


class TestCanonicalEncodingCache:
    def test_encoder_called_once_across_requests(self, canon_csv, monkeypatch):
        import core.qa as qa
        # Clear any module-level cache between tests.
        if hasattr(qa, "_reset_canonical_cache"):
            qa._reset_canonical_cache()

        emb = _CountingEmbedder()
        qa.try_canonical_answer("Học phí?", emb, canon_csv, threshold=0.99)
        qa.try_canonical_answer("Lịch thi?", emb, canon_csv, threshold=0.99)

        assert emb.corpus_encode_calls == 1, (
            f"canonical corpus encoded {emb.corpus_encode_calls} times — "
            "should be cached after the first request"
        )

    def test_cache_invalidates_on_csv_change(self, canon_csv, monkeypatch):
        import core.qa as qa
        if hasattr(qa, "_reset_canonical_cache"):
            qa._reset_canonical_cache()

        emb = _CountingEmbedder()
        qa.try_canonical_answer("Học phí?", emb, canon_csv, threshold=0.99)

        # Rewrite the CSV with a different mtime → cache must invalidate.
        import os, time
        time.sleep(0.01)
        canon_csv.write_text(
            "question,answer\n"
            "Câu mới 1?,A1\nCâu mới 2?,A2\nCâu mới 3?,A3\n",
            encoding="utf-8",
        )
        # Bump mtime explicitly (filesystem granularity safety).
        future = time.time() + 10
        os.utime(canon_csv, (future, future))

        qa.try_canonical_answer("Học phí?", emb, canon_csv, threshold=0.99)
        assert emb.corpus_encode_calls == 2, (
            "cache did not invalidate after the CSV changed"
        )
