"""Phase 02 Cycle 6 — chunking input validation + span tracking.

simple_chunk must reject pathological overlap/chunk_size pairs that would
spin in an infinite loop. legal_chunk_article_based must keep span_start /
span_end consistent for sub-chunks emitted by _split_article_if_needed —
the "(tiếp)" header injected into continuation chunks breaks naive
text.find() lookups.
"""

from __future__ import annotations

import pytest


class TestSimpleChunkOverlapValidation:
    def test_overlap_equal_to_chunk_size_raises(self):
        from core.chunking import simple_chunk

        with pytest.raises(ValueError):
            simple_chunk("a" * 5000, "doc.md", chunk_size=200, overlap=200)

    def test_overlap_greater_than_chunk_size_raises(self):
        from core.chunking import simple_chunk

        with pytest.raises(ValueError):
            simple_chunk("a" * 5000, "doc.md", chunk_size=200, overlap=300)

    def test_negative_overlap_raises(self):
        from core.chunking import simple_chunk

        with pytest.raises(ValueError):
            simple_chunk("a" * 5000, "doc.md", chunk_size=200, overlap=-1)

    def test_zero_chunk_size_raises(self):
        from core.chunking import simple_chunk

        with pytest.raises(ValueError):
            simple_chunk("a" * 5000, "doc.md", chunk_size=0, overlap=0)

    def test_negative_chunk_size_raises(self):
        from core.chunking import simple_chunk

        with pytest.raises(ValueError):
            simple_chunk("a" * 5000, "doc.md", chunk_size=-100, overlap=10)

    def test_valid_call_still_works(self):
        from core.chunking import simple_chunk

        chunks = simple_chunk("a" * 1000, "doc.md", chunk_size=200, overlap=50)
        assert len(chunks) > 0
        for c in chunks:
            assert "text" in c and "meta" in c
            assert c["meta"]["span_end"] > c["meta"]["span_start"]


class TestLegalChunkArticleSpanTracking:
    def test_split_article_continuation_spans_are_inside_source(self):
        """Continuation sub-chunks include a synthetic '(tiếp)' header,
        which cannot be located via text.find() in the original document.
        Span values must therefore be consistent (>=0, end > start, end <= len(text))
        even for those continuation chunks."""
        from core.chunking import legal_chunk_article_based

        body = "\n".join([f"{i}. Khoản số {i} với nội dung dài " + ("xxx " * 80)
                          for i in range(1, 8)])
        long_article = "Điều 99. Tiêu đề\n" + body
        text = "Phần mở đầu...\n" + long_article + "\nPhần cuối..."

        chunks = legal_chunk_article_based(text, "doc.md", max_chars=500)
        assert len(chunks) >= 2, "Expected article to split into multiple sub-chunks"

        for c in chunks:
            meta = c["meta"]
            start = meta["span_start"]
            end = meta["span_end"]
            assert start >= 0, f"span_start={start} for chunk {meta.get('sub_chunk')}"
            assert end > start, f"span_end={end} <= span_start={start}"
            assert end <= len(text), f"span_end={end} > len(text)={len(text)}"

    def test_first_subchunk_locatable_in_source(self):
        from core.chunking import legal_chunk_article_based

        body = "\n".join([f"{i}. Khoản số {i} " + ("y" * 200) for i in range(1, 6)])
        long_article = "Điều 7. Quy định\n" + body
        text = "Mở đầu\n" + long_article

        chunks = legal_chunk_article_based(text, "doc.md", max_chars=400)
        first_sub = next((c for c in chunks if c["meta"].get("sub_chunk", 1) == 1), None)
        assert first_sub is not None
        # First sub-chunk starts where the article header lives
        assert text[first_sub["meta"]["span_start"]:].startswith("Điều 7")
