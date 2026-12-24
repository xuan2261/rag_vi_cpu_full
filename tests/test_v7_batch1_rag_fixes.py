"""Focused tests for V7 Batch 1 (Đợt 1) RAG accuracy, chunking, fusion, and validation fixes."""

from __future__ import annotations

import numpy as np

from core.chunking import (
    DEFAULT_CHUNK_SIZE,
    _split_article_if_needed,
    build_contextual_index_text,
    legal_chunk_article_based,
    simple_chunk,
)
from core.context_pkg.dedup import deduplicate_by_article_topic
from core.intent_classifier import IntentClassifier
from core.kb_router_tiebreak import rrf_merge_by_kb
from core.search import format_context_with_token_limit
from core.subsection_rules import should_skip
from core.text_pkg.streaming_orchestrator import normalize_streaming_answer_text
from core.validation.hallucination_check import (
    assess_hallucination_score,
    count_content_tokens,
)
from core.validation.response_validator_core import ResponseValidator
from utils.legal_utils import RE_ARTICLE, RE_SECTION, detect_role_from_chunk


# ---------------------------------------------------------------------------
# 1. utils/legal_utils.py
# ---------------------------------------------------------------------------

def test_legal_regex_supports_letter_articles_colons_and_roman_sections():
    sample = (
        "Chương II\n"
        "Mục 3\n"
        "Điều 1. Mở đầu\n"
        "Điều 2: Quy định hai\n"
        "Điều 1a. Bổ sung\n"
        "Điều 12b: Bổ sung tiếp\n"
    )
    assert RE_ARTICLE.findall(sample) == ["1", "2", "1a", "12b"]
    assert RE_SECTION.findall(sample) == [("Chương", "II"), ("Mục", "3")]
    assert RE_SECTION.findall("chương viii\nmục iv") == [("chương", "viii"), ("mục", "iv")]


def test_detect_role_from_chunk_has_no_cross_doc_leak():
    assert detect_role_from_chunk("Điều 10. Nội dung trung lập về tài chính") == "khac"
    assert detect_role_from_chunk("Điều 11. Thủ tục hành chính nội bộ") == "khac"
    assert detect_role_from_chunk("Điều 12. Bảo mật hồ sơ") == "khac"
    assert detect_role_from_chunk("Phụ lục IV. Bảng biểu tổng hợp") == "khac"
    # ROLE_HINTS stays intact (incl. Phụ lục III tested by test_role_rank.py)
    assert detect_role_from_chunk("Phụ lục III. Bảng biểu tổng hợp") == "giang_vien"
    assert detect_role_from_chunk("Tiêu chuẩn nghiên cứu viên") == "nghien_cuu"
    assert detect_role_from_chunk("Quy định đối với giảng viên") == "giang_vien"


# ---------------------------------------------------------------------------
# 2. core/chunking.py
# ---------------------------------------------------------------------------

def test_default_chunk_size_is_900():
    assert DEFAULT_CHUNK_SIZE == 900


def test_contextual_index_text_prepends_context_and_chapter_section():
    chunk = {
        "text": "Nội dung điều khoản.",
        "meta": {
            "source": "docs/quyche.docx",
            "chapter": "Chương II. Đào tạo",
            "section": "Mục 1. Tuyển sinh",
            "article_full": "Điều 5. Điều kiện",
        },
    }
    idx_text = build_contextual_index_text(chunk, kb="daotao")
    assert idx_text.startswith("Ngữ cảnh:\n")
    assert "Chương: Chương II. Đào tạo" in idx_text
    assert "Mục: Mục 1. Tuyển sinh" in idx_text
    assert idx_text.index("Ngữ cảnh:") < idx_text.index("Nội dung:")


def test_legal_chunk_tracks_chapters_preamble_short_articles_and_subarticles():
    text = (
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\n"
        "Quy chế áp dụng cho toàn đơn vị.\n"
        "Chương I. Quy định chung\n"
        "Mục 1. Phạm vi\n"
        "Điều 1. Phạm vi áp dụng chi tiết cho mọi đơn vị.\n"
        "Điều 2. Quy định ngắn.\n"
        "Điều 2a: Bổ sung ngắn.\n"
    )
    chunks = legal_chunk_article_based(text, "qc.docx")
    assert chunks[0]["meta"]["chunk_type"] == "preamble"
    assert chunks[0]["meta"]["article"] == "Phần mở đầu"
    assert chunks[0]["meta"]["order"] == 0

    art_chunks = [c for c in chunks if c["meta"]["chunk_type"] == "article"]
    assert [c["meta"]["article_number"] for c in art_chunks] == ["1", "2", "2a"]
    assert [c["meta"]["order"] for c in art_chunks] == [1, 2, 3]
    for c in art_chunks:
        assert c["meta"]["chapter"] == "Chương I. Quy định chung"
        assert c["meta"]["section"] == "Mục 1. Phạm vi"


def test_legal_chunk_zero_loss_fallback_and_simple_chunk_min_len():
    plain = "Hướng dẫn thực hiện công văn số 123 về báo cáo định kỳ hàng quý."
    chunks = legal_chunk_article_based(plain, "cv.txt")
    assert len(chunks) >= 1
    assert chunks[0]["meta"]["chunk_type"] == "simple"
    assert "công văn số 123" in chunks[0]["text"]

    assert len(simple_chunk("1234567890", "short.txt")) == 1
    assert simple_chunk("123456789", "tiny.txt") == []


def test_split_article_splits_at_max_chars_and_sub_splits_long_khoan():
    body = "1) " + ("Nội dung rất dài của khoản một. " * 60)
    article = "Điều 9. Tiêu đề điều\n" + body
    parts = _split_article_if_needed(article, max_chars=400)
    assert len(parts) >= 3
    for p in parts:
        assert len(p) <= 400
    assert any("(tiếp)" in p for p in parts[1:])


# ---------------------------------------------------------------------------
# 3. config/subsection_rules.yaml
# ---------------------------------------------------------------------------

def test_non_cntt_exemption_query_does_not_drop_passages():
    rules_path = "config/subsection_rules.yaml"
    passage = "Điều 5. Học viên được miễn điều kiện thực tập khi có kinh nghiệm làm việc."
    assert should_skip(passage, "điều kiện miễn thực tập", rules_path) is not True
    # Explicit CNTT exemption query still skips unrelated passages
    assert (
        should_skip(
            "Điều 5. Quy định điều kiện chung cho học viên.",
            "miễn điều kiện công nghệ thông tin",
            rules_path,
        )
        is True
    )
    assert (
        should_skip(
            "Điều 5. Quy định điều kiện chung cho học viên.",
            "không cần điều kiện tin học",
            rules_path,
        )
        is True
    )


# ---------------------------------------------------------------------------
# 4. core/search.py contiguous citation numbers
# ---------------------------------------------------------------------------

def test_format_context_citations_contiguous_after_skip(monkeypatch):
    monkeypatch.setattr("core.search._should_skip_for_query", lambda text, _q: "SKIP" in text)
    items = [
        {"meta": {"source": "a.txt", "article": "Điều 1"}, "text": "SKIP this"},
        {"meta": {"source": "b.txt", "article": "Điều 2"}, "text": "Keep first"},
        {"meta": {"source": "c.txt", "article": "Điều 3"}, "text": "SKIP this too"},
        {"meta": {"source": "d.txt", "article": "Điều 4"}, "text": "Keep second"},
    ]
    formatted = format_context_with_token_limit(items, max_tokens=2000, query="q")
    assert "[1] Điều 2" in formatted
    assert "[2] Điều 4" in formatted
    assert "[3]" not in formatted
    assert "[4]" not in formatted


# ---------------------------------------------------------------------------
# 5. core/context_pkg/dedup.py cross-document key
# ---------------------------------------------------------------------------

def test_dedup_keeps_same_article_number_from_different_sources():
    a = {"meta": {"source": r"C:\kb\DocA.docx", "article": "Điều 5", "chunk_index": 0}, "text": "A", "rerank_score": 0.9}
    b = {"meta": {"source": "/kb/DocB.docx", "article": "Điều 5", "chunk_index": 0}, "text": "B", "rerank_score": 0.8}
    kept = deduplicate_by_article_topic([a, b])
    assert len(kept) == 2


# ---------------------------------------------------------------------------
# 6. core/kb_router_tiebreak.py chunk_index in doc_id
# ---------------------------------------------------------------------------

def test_rrf_merge_by_kb_keeps_subchunks_with_distinct_chunk_index():
    merged = rrf_merge_by_kb(
        {
            "kb_a": [
                {"text": "part 0", "meta": {"source": "doc.pdf", "order": 2, "chunk_index": 0}},
                {"text": "part 1", "meta": {"source": "doc.pdf", "order": 2, "chunk_index": 1}},
            ]
        },
        top_n=5,
    )
    assert [d["text"] for d in merged] == ["part 0", "part 1"]


# ---------------------------------------------------------------------------
# 7. core/pipeline_executor.py raw query dense encode, supports_model_id, RRF
# ---------------------------------------------------------------------------

def test_hybrid_search_encodes_raw_norm_query_and_guards_model_id(monkeypatch):
    from core import pipeline_executor

    captured = {}

    class FakeEmb:
        def encode(self, texts, normalize_embeddings=True):
            captured["encoded"] = list(texts)
            return np.array([[1.0, 0.0]], dtype="float32")

    class FakeIndex:
        def search(self, _emb, k):
            return np.array([[0.9, 0.8]]), np.array([[0, 1]])

    class FakeCache:
        supports_model_id = True

        def get(self, text, model_id=""):
            captured["cache_get"] = (text, model_id)
            return None

        def put(self, text, _vec, model_id=""):
            captured["cache_put"] = (text, model_id)

    cfg = pipeline_executor.get_config()
    monkeypatch.setattr(cfg, "USE_PARALLEL_SEARCH", False)
    monkeypatch.setattr("core.cache.get_embedding_cache", lambda: FakeCache())
    monkeypatch.setattr("core.model_initializer.get_current_emb_path", lambda: "emb-v2")
    monkeypatch.setattr(pipeline_executor, "expand_query", lambda q: q + " keyword_stuff")

    chunks = [
        {"text": "chunk 0", "meta": {"source": "a.txt", "role": "khac"}},
        {"text": "chunk 1", "meta": {"source": "b.txt", "role": "khac"}},
    ]
    res = pipeline_executor.hybrid_search(
        "Điều kiện tuyển sinh", FakeIndex(), None, chunks, FakeEmb(), top_k=2, pool=2
    )
    assert len(res) == 2
    assert "keyword_stuff" not in captured["encoded"][0]
    assert captured["cache_get"][1] == "emb-v2"
    assert captured["cache_put"][1] == "emb-v2"


# ---------------------------------------------------------------------------
# 8. core/text_pkg/streaming_orchestrator.py removes hardcoded rewriters
# ---------------------------------------------------------------------------

def test_streaming_orchestrator_skips_hardcoded_domain_rewriters():
    out, actions = normalize_streaming_answer_text(
        "Trưởng khoa có nhiệm vụ quản lý chuyên môn [1].",
        question="Nhiệm vụ của trưởng khoa là gì?",
        context="[1] Điều 5. Các khoa giảng viên quản lý chuyên môn.",
        num_passages=1,
    )
    for forbidden in (
        "corrected_truong_khoa_scope",
        "rewrote_exam_eligibility_from_context",
        "rewrote_retake_answer_from_context",
        "fixed_starter_lecturer_time_alternative",
        "rewrote_starter_lecturer_from_context",
    ):
        assert forbidden not in actions
    assert "Trưởng khoa" in out


# ---------------------------------------------------------------------------
# 9. core/intent_classifier.py boundary matching
# ---------------------------------------------------------------------------

def test_intent_classifier_rejects_substring_false_positive():
    clf = IntentClassifier(config_path="nonexistent.yaml")
    score, matched = clf._calculate_keyword_score("canhbao dieukhien", ["canh", "dieu"])
    assert score == 0.0
    assert matched == []

    score_ok, matched_ok = clf._calculate_keyword_score("dieu 15 quy dinh", ["dieu"])
    assert score_ok > 0.0
    assert matched_ok == ["dieu"]


# ---------------------------------------------------------------------------
# 10. validation: hallucination_check + response_validator_core + retry_orchestrator
# ---------------------------------------------------------------------------

def test_hallucination_keeps_short_numbers_and_ignores_accented_stopwords():
    assert count_content_tokens("6 2 80 5 và là của với") == 4
    score = assess_hallucination_score("Đạt 80 điểm trong 6 tháng", "Đạt 50 điểm trong 2 tháng")
    assert score > 0.0


def test_validator_does_not_flag_unstructured_format_when_citations_present():
    res = ResponseValidator().validate("Thời gian đào tạo là 4 năm [1].")
    assert res.has_citations is True
    assert res.has_structured_format is False
    assert "Response lacks structured format" not in res.issues
    assert res.is_valid is True


def test_hybrid_search_uses_weighted_rrf_not_minmax(monkeypatch):
    from core import pipeline_executor

    class FakeEmb:
        def encode(self, _texts, normalize_embeddings=True):
            return np.array([[1.0, 0.0]], dtype="float32")

    class FakeIndex:
        def search(self, _emb, _k):
            # Massive raw FAISS score gap: 0.99 vs 0.10 vs 0.09
            return np.array([[0.99, 0.10, 0.09]]), np.array([[0, 1, 2]])

    class FakeBM25:
        def get_scores(self, _toks):
            # Chunk 1 ranks #1 in BM25, chunk 0 ranks #2
            return np.array([1.0, 100.0, 0.0])

    class FakeCache:
        def get(self, _text):
            return None

        def put(self, _text, _vec):
            pass

    cfg = pipeline_executor.get_config()
    monkeypatch.setattr(cfg, "USE_PARALLEL_SEARCH", False)
    monkeypatch.setattr(cfg, "RRF_K", 60)
    monkeypatch.setattr("core.cache.get_embedding_cache", lambda: FakeCache())

    chunks = [
        {"text": "c0", "meta": {"source": "a.txt", "role": "khac"}},
        {"text": "c1", "meta": {"source": "b.txt", "role": "khac"}},
        {"text": "c2", "meta": {"source": "c.txt", "role": "khac"}},
    ]
    # With alpha=0.5, chunk 0 (fa#1, bm#2) and chunk 1 (fa#2, bm#1) tie in RRF;
    # with alpha=0.3 (favor BM25), chunk 1 beats chunk 0 cleanly.
    res = pipeline_executor.hybrid_search(
        "quy chế đào tạo", FakeIndex(), FakeBM25(), chunks, FakeEmb(),
        top_k=3, pool=3, alpha=0.3, bm25_boost=1.0,
    )
    assert res[0]["text"] == "c1"


def test_retry_orchestrator_prompt_requests_inline_citations():
    from types import SimpleNamespace
    from core.validation.retry_orchestrator import validate_response_with_feedback

    seen = {}

    class FakeLLM:
        def create_chat_completion(self, messages, **_kwargs):
            seen["messages"] = messages
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                "Thời gian đào tạo là 4 năm theo quy chế hiện hành "
                                "được áp dụng cho toàn bộ học viên hệ chính quy [1]."
                            )
                        }
                    }
                ]
            }

    ans, fb = validate_response_with_feedback(
        ans="Thời gian đào tạo là 4 năm?",
        context=(
            "[1] Thời gian đào tạo là 4 năm theo quy chế hiện hành "
            "được áp dụng cho toàn bộ học viên hệ chính quy."
        ),
        question="Thời gian đào tạo là 4 năm?",
        ctx_items=[{"text": "Thời gian đào tạo là 4 năm.", "meta": {"source": "a.txt"}, "rerank_score": 0.8}],
        llm=FakeLLM(),
        config=SimpleNamespace(MAX_TOKENS=256, TOP_P=0.9),
        clean_response_text=lambda s: s,
        nice_title=lambda s: s,
    )
    assert fb["final_action"] == "retry"
    assert "[1], [2]" in seen["messages"][0]["content"]
    assert "[1], [2]" in seen["messages"][1]["content"]
    assert "[1]" in ans

