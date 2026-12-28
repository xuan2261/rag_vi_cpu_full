"""Batch 3 tests for core.parent_child_expander and ask_pipeline wiring."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Dict, List

import pytest

from core.chunking import legal_chunk_article_based
from core.parent_child_expander import (
    __all__ as EXPANDER_ALL,
    _article_group_key,
    _strip_continuation_header,
    expand_to_parent_articles,
    get_parent_child_settings,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
HVHQ_DOCX = REPO_ROOT / "data" / "daotao" / "QuyCheDaoTaoDaiHoc_HVHQ.docx"


def _extract_docx_text(path: Path) -> str:
    from docx import Document
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(path)
    parts: List[str] = []
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para_text = Paragraph(child, doc).text
            if para_text and para_text.strip():
                parts.append(para_text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            for row in table.rows:
                seen_tc = set()
                cell_texts = []
                for cell in row.cells:
                    if id(cell._tc) in seen_tc:
                        continue
                    seen_tc.add(id(cell._tc))
                    cleaned = " ".join(cell.text.split())
                    if cleaned:
                        cell_texts.append(cleaned)
                if cell_texts:
                    parts.append(" | ".join(cell_texts))
    return "\n".join(parts)


def _make_multi_chunk_article(source: str = "quyche.docx", article_num: str = "10") -> List[Dict]:
    header = f"Điều {article_num}. Quy định đánh giá học phần"
    texts = [
        f"{header}\n1. Nội dung mở đầu điều khoản chính.",
        f"{header}\n(tiếp)\n2. Nội dung chi tiết khoản hai.",
        f"{header}\n(tiếp)\n3. Nội dung chi tiết khoản ba.",
        f"{header}\n(tiếp)\n4. Nội dung kết thúc khoản bốn.",
    ]
    return [
        {
            "text": text,
            "meta": {
                "source": source,
                "order": 1,
                "chunk_index": idx,
                "article": header,
                "article_number": article_num,
                "chunk_type": "article",
                "sub_chunk": idx + 1,
            },
        }
        for idx, text in enumerate(texts)
    ]


def test_public_surface_and_env_settings(monkeypatch):
    assert list(EXPANDER_ALL) == ["expand_to_parent_articles", "get_parent_child_settings"]

    monkeypatch.delenv("PARENT_CHILD_MAX_CHARS", raising=False)
    monkeypatch.delenv("PARENT_CHILD_MAX_SIBLINGS", raising=False)
    assert get_parent_child_settings() == {"max_chars": 3000, "max_siblings": 4}

    monkeypatch.setenv("PARENT_CHILD_MAX_CHARS", "1500")
    monkeypatch.setenv("PARENT_CHILD_MAX_SIBLINGS", "3")
    assert get_parent_child_settings() == {"max_chars": 1500, "max_siblings": 3}

    monkeypatch.setenv("PARENT_CHILD_MAX_CHARS", "not-an-int")
    assert get_parent_child_settings()["max_chars"] == 3000


def test_strip_continuation_header_and_group_key():
    raw = "Điều 10. Tiêu đề\n(tiếp)\n\n\n2. Nội dung khoản hai."
    assert _strip_continuation_header(raw) == "2. Nội dung khoản hai."
    plain = "Điều 10. Tiêu đề\n1. Nội dung gốc."
    assert _strip_continuation_header(plain) == plain

    assert _article_group_key({"meta": {"chunk_type": "preamble", "source": "a.docx"}}) is None
    assert _article_group_key({"meta": "bad"}) is None
    assert _article_group_key(
        {"meta": {"source": "a.docx", "article_number": " 12A ", "chunk_type": "article"}}
    ) == ("a.docx", "art:12a")
    assert _article_group_key(
        {"meta": {"source": "a.docx", "order": 5, "chunk_type": "article"}}
    ) == ("a.docx", "ord:5")
    assert _article_group_key(
        {"meta": {"source": "a.docx", "order": 5, "chunk_type": "section"}}
    ) is None


def test_synthetic_multi_subchunk_stitching_and_zero_mutation(monkeypatch):
    monkeypatch.delenv("PARENT_CHILD_MAX_CHARS", raising=False)
    monkeypatch.delenv("PARENT_CHILD_MAX_SIBLINGS", raising=False)

    all_chunks = _make_multi_chunk_article()
    matched = copy.deepcopy(all_chunks[2])
    matched["rerank_score"] = 0.91
    matched["score"] = 0.85
    matched["rrf_score"] = 0.032
    matched["low_confidence"] = False
    matched["fast_path"] = True
    selected = [matched]

    selected_before = copy.deepcopy(selected)
    all_before = copy.deepcopy(all_chunks)

    expanded = expand_to_parent_articles(
        selected,
        all_chunks,
        max_passage_chars=2400,
        max_total_chars=6000,
        max_siblings_per_article=3,
    )

    assert len(expanded) == 1
    out = expanded[0]
    assert out["meta"]["parent_expanded"] is True
    assert out["meta"]["expanded_chunk_indices"] == [0, 2, 3]
    assert "1. Nội dung mở đầu điều khoản chính." in out["text"]
    assert "3. Nội dung chi tiết khoản ba." in out["text"]
    assert "4. Nội dung kết thúc khoản bốn." in out["text"]
    assert "\n(tiếp)\n" not in out["text"]
    assert out["text"].count("Điều 10. Quy định đánh giá học phần") == 1

    # Scores & flags preserved
    assert out["rerank_score"] == 0.91
    assert out["score"] == 0.85
    assert out["rrf_score"] == 0.032
    assert out["low_confidence"] is False
    assert out["fast_path"] is True

    # Zero mutation of inputs
    assert selected == selected_before
    assert all_chunks == all_before

    # When 4 siblings allowed, pulls #0 intro + #1 + #2 + #3
    expanded_full = expand_to_parent_articles(
        selected,
        all_chunks,
        max_passage_chars=2400,
        max_total_chars=6000,
        max_siblings_per_article=4,
    )
    assert expanded_full[0]["meta"]["expanded_chunk_indices"] == [0, 1, 2, 3]
    assert "2. Nội dung chi tiết khoản hai." in expanded_full[0]["text"]
    assert "\n(tiếp)\n" not in expanded_full[0]["text"]


def test_deduplicates_multiple_subchunks_of_same_article():
    all_chunks = _make_multi_chunk_article()
    first_hit = copy.deepcopy(all_chunks[2])
    first_hit["rerank_score"] = 0.95
    second_hit = copy.deepcopy(all_chunks[1])
    second_hit["rerank_score"] = 0.60

    other = {
        "text": "Điều 11. Khác.\nNội dung khác.",
        "meta": {"source": "quyche.docx", "order": 2, "chunk_index": 0, "article_number": "11", "chunk_type": "article"},
        "rerank_score": 0.50,
    }
    all_chunks.append(other)

    expanded = expand_to_parent_articles([first_hit, second_hit, other], all_chunks)
    assert len(expanded) == 2
    assert expanded[0]["meta"]["article_number"] == "10"
    assert expanded[0]["rerank_score"] == 0.95
    assert expanded[0]["meta"]["parent_expanded"] is True
    assert expanded[1]["meta"]["article_number"] == "11"
    assert expanded[1]["rerank_score"] == 0.50


def test_budget_caps_never_shrink_matched_child(monkeypatch):
    monkeypatch.delenv("PARENT_CHILD_MAX_CHARS", raising=False)
    monkeypatch.delenv("PARENT_CHILD_MAX_SIBLINGS", raising=False)

    header = "Điều 5. Ngân sách"
    c0 = {"text": f"{header}\n" + "A" * 180, "meta": {"source": "d.docx", "article_number": "5", "chunk_index": 0, "chunk_type": "article"}}
    c1 = {"text": f"{header}\n(tiếp)\n" + "B" * 220, "meta": {"source": "d.docx", "article_number": "5", "chunk_index": 1, "chunk_type": "article"}}
    c2 = {"text": f"{header}\n(tiếp)\n" + "C" * 200, "meta": {"source": "d.docx", "article_number": "5", "chunk_index": 2, "chunk_type": "article"}}
    other0 = {"text": "Điều 6. Tiếp\n" + "D" * 180, "meta": {"source": "d.docx", "article_number": "6", "chunk_index": 0, "chunk_type": "article"}}
    other1 = {"text": "Điều 6. Tiếp\n(tiếp)\n" + "E" * 180, "meta": {"source": "d.docx", "article_number": "6", "chunk_index": 1, "chunk_type": "article"}}

    all_chunks = [c0, c1, c2, other0, other1]

    # Tight max_passage_chars smaller than matched child: keeps full child, no expansion
    tight = expand_to_parent_articles([copy.deepcopy(c1)], all_chunks, max_passage_chars=50, max_total_chars=6000)
    assert len(tight) == 1
    assert tight[0]["text"] == c1["text"]
    assert tight[0]["meta"]["parent_expanded"] is False
    assert tight[0]["meta"]["expanded_chunk_indices"] == [1]

    # Tight max_total_chars allows first article to expand, blocks second from expanding
    total_limited = expand_to_parent_articles(
        [copy.deepcopy(c1), copy.deepcopy(other1)],
        all_chunks,
        max_passage_chars=1000,
        max_total_chars=len(c1["text"]) + len(c0["text"]) + len(other1["text"]) + 50,
    )
    assert total_limited[0]["meta"]["parent_expanded"] is True
    assert total_limited[1]["text"] == other1["text"]
    assert total_limited[1]["meta"]["parent_expanded"] is False


def test_single_chunk_preamble_and_empty_inputs():
    preamble = {
        "text": "QUY CHẾ ĐÀO TẠO ĐẠI HỌC\nHọc viện Hải quân",
        "meta": {"source": "quyche.docx", "order": 0, "chunk_index": 0, "chunk_type": "preamble"},
        "score": 0.4,
    }
    single = {
        "text": "Điều 1. Phạm vi điều chỉnh\nQuy chế này quy định đào tạo.",
        "meta": {"source": "quyche.docx", "order": 1, "chunk_index": 0, "article_number": "1", "chunk_type": "article"},
        "score": 0.8,
    }
    assert expand_to_parent_articles([], [preamble, single]) == []

    no_corpus = expand_to_parent_articles([single], [])
    assert len(no_corpus) == 1
    assert no_corpus[0]["text"] == single["text"]
    assert no_corpus[0] is not single
    assert no_corpus[0]["meta"] is not single["meta"]

    out = expand_to_parent_articles([preamble, single], [preamble, single])
    assert len(out) == 2
    assert out[0]["text"] == preamble["text"]
    assert "parent_expanded" not in out[0]["meta"]
    assert out[1]["text"] == single["text"]
    assert "parent_expanded" not in out[1]["meta"]


def test_real_hvhq_docx_expands_tail_subchunk_to_include_intro(monkeypatch):
    if not HVHQ_DOCX.exists():
        pytest.skip(f"Missing fixture DOCX: {HVHQ_DOCX}")

    monkeypatch.delenv("PARENT_CHILD_MAX_CHARS", raising=False)
    monkeypatch.delenv("PARENT_CHILD_MAX_SIBLINGS", raising=False)

    doc_text = _extract_docx_text(HVHQ_DOCX)
    chunks = legal_chunk_article_based(doc_text, str(HVHQ_DOCX))
    assert len(chunks) > 0

    split_tails = [c for c in chunks if c.get("meta", {}).get("sub_chunk", 0) >= 2]
    assert split_tails, "Expected at least one split article in HVHQ DOCX"

    tail = copy.deepcopy(split_tails[0])
    art_num = tail["meta"]["article_number"]
    intro = next(
        c
        for c in chunks
        if c.get("meta", {}).get("article_number") == art_num
        and c.get("meta", {}).get("chunk_index") == 0
    )
    tail["rerank_score"] = 0.88

    expanded = expand_to_parent_articles(
        [tail],
        chunks,
        max_passage_chars=2400,
        max_total_chars=6000,
    )
    assert len(expanded) == 1
    out = expanded[0]
    assert out["meta"]["parent_expanded"] is True
    assert 0 in out["meta"]["expanded_chunk_indices"]
    assert tail["meta"]["chunk_index"] in out["meta"]["expanded_chunk_indices"]
    assert out["rerank_score"] == 0.88
    assert intro["text"] in out["text"]
    assert _strip_continuation_header(tail["text"]) in out["text"]
    assert "\n(tiếp)\n" not in out["text"]


def test_kept_tail_header_visible_when_intro_excluded():
    all_chunks = _make_multi_chunk_article()
    all_chunks[0]["text"] = "Điều 10. Quy định đánh giá học phần\n" + "X" * 3000
    tail = copy.deepcopy(all_chunks[2])

    expanded = expand_to_parent_articles(
        [tail],
        all_chunks,
        max_passage_chars=len(all_chunks[2]["text"]) + len(_strip_continuation_header(all_chunks[3]["text"])) + 50,
        max_total_chars=6000,
        max_siblings_per_article=2,
    )
    assert len(expanded) == 1
    out = expanded[0]
    assert out["meta"]["parent_expanded"] is True
    assert out["meta"]["expanded_chunk_indices"] == [2, 3]
    assert out["text"].startswith("Điều 10. Quy định đánh giá học phần\n(tiếp)\n3.")
    assert "4. Nội dung kết thúc khoản bốn." in out["text"]
    assert out["text"].count("\n(tiếp)\n") == 1
