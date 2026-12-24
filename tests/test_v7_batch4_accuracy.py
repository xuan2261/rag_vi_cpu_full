"""V7 Batch 4 tests for title-scoped chunking, diversity cap, query-aware expansion,
citation alignment, and offline 68-case benchmark accuracy targets.
"""

from __future__ import annotations

import copy
import sys
import types
from pathlib import Path

import numpy as np

from core.adaptive_fast_path import apply_fast_path_scores
from core.chunking import legal_chunk_article_based
from core.parent_child_expander import expand_to_parent_articles
from core.query import EDU_EXPANSIONS, decompose_query
from core.search import format_context_with_token_limit
from routes.retrieval_retry import format_context_with_kept
from utils.legal_utils import detect_role_and_rank_from_query

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_title_scoped_chunking_prevents_daotao_and_general_poisoning():
    from scripts import benchmark_v7

    dt_docs = benchmark_v7._load_docs_for_kb("daotao")
    assert dt_docs, "Expected real daotao docs"
    dt_chunks = []
    for doc in dt_docs:
        dt_chunks.extend(legal_chunk_article_based(doc["text"], doc["path"]))
    assert dt_chunks
    non_khac = [c for c in dt_chunks if c["meta"]["role"] != "khac"]
    # Only titles containing explicit role hints (e.g. Điều 6, Điều 49) are tagged
    assert {c["meta"].get("article_number") for c in non_khac}.issubset({"6", "49"})
    assert len(non_khac) / len(dt_chunks) < 0.10
    assert all(
        c["meta"]["role"] == "khac"
        for c in dt_chunks
        if c["meta"].get("article_number") not in {"6", "49"}
    )

    cd_text = (
        "QUY ĐỊNH VỀ GIẢNG VIÊN\n"
        "Áp dụng cho giảng viên trong toàn quân.\n"
        "Điều 1. Phạm vi điều chỉnh\n"
        "Quy định tiêu chuẩn đối với giảng viên và nghiên cứu viên.\n"
        "Điều 20. Giảng viên chính học viện chuyên ngành\n"
        "Tiêu chuẩn cụ thể.\n"
    )
    cd_chunks = legal_chunk_article_based(cd_text, "TieuChuanChucDanhSQKT.docx")
    preamble = next(c for c in cd_chunks if c["meta"]["chunk_type"] == "preamble")
    art1 = next(c for c in cd_chunks if c["meta"].get("article_number") == "1")
    art20 = next(c for c in cd_chunks if c["meta"].get("article_number") == "20")
    assert preamble["meta"]["role"] == "khac"
    assert art1["meta"]["role"] == "khac"
    assert "rank" not in art1["meta"]
    assert art20["meta"]["role"] == "giang_vien"
    assert art20["meta"]["rank"] == "chinh"


def test_detect_role_rank_recognizes_tap_su_and_moi_without_overriding_senior():
    assert detect_role_and_rank_from_query("Thời gian tập sự cho giảng viên mới là bao lâu?") == (
        "giang_vien",
        "khoi_dau",
    )
    assert detect_role_and_rank_from_query("Giảng viên tập sự cần điều kiện gì?") == (
        "giang_vien",
        "khoi_dau",
    )
    assert detect_role_and_rank_from_query("Quy định mới cho giảng viên chính") == (
        "giang_vien",
        "chinh",
    )
    assert detect_role_and_rank_from_query("Tiêu chuẩn mới cho giảng viên cao cấp") == (
        "giang_vien",
        "cao_cap",
    )


def test_edu_expansions_and_decompose_query_lock_wrapper(monkeypatch):
    exp_map = dict(EDU_EXPANSIONS)
    assert exp_map.get("kết thúc môn") == "kết thúc học phần"
    assert exp_map.get("vào phòng thi") == "điều kiện dự thi kết thúc học phần"

    called = {"locked": 0, "direct": 0}

    class FakeLLM:
        def create_chat_completion(self, **kwargs):
            called["direct"] += 1
            return {"choices": [{"message": {"content": "Tiểu câu 1\nTiểu câu 2"}}]}

    import core.model_initializer as mi

    def fake_locked(llm, **kwargs):
        called["locked"] += 1
        return llm.create_chat_completion(**kwargs)

    monkeypatch.setattr(mi, "call_llm_locked", fake_locked, raising=False)
    subs = decompose_query(FakeLLM(), "Câu hỏi phức tạp")
    assert subs == ["Tiểu câu 1", "Tiểu câu 2"]
    assert called == {"locked": 1, "direct": 1}

    # Direct fallback when call_llm_locked is absent
    monkeypatch.delattr(mi, "call_llm_locked", raising=False)
    subs_fallback = decompose_query(FakeLLM(), "Câu hỏi phức tạp")
    assert subs_fallback == ["Tiểu câu 1", "Tiểu câu 2"]
    assert called == {"locked": 1, "direct": 2}


def test_hybrid_search_skips_role_bias_on_comparison_query(monkeypatch):
    from core import cache, pipeline_executor

    class _DummyCache:
        supports_model_id = False

        def get(self, *args, **kwargs):
            return None

        def put(self, *args, **kwargs):
            return None

    monkeypatch.setattr(cache, "get_embedding_cache", lambda: _DummyCache())
    # Chunk 0 (nghien_cuu/chinh) ranks #1 in both FAISS and BM25;
    # Chunk 1 (giang_vien/chinh) ranks #2 in both.
    monkeypatch.setattr(
        pipeline_executor,
        "parallel_search_sync",
        lambda **kwargs: ({0: 0.90, 1: 0.85}, {0: 10.0, 1: 9.0}),
    )

    chunks = [
        {
            "text": "Điều 11. Nghiên cứu viên chính",
            "meta": {"source": "cd.docx", "article_number": "11", "role": "nghien_cuu", "rank": "chinh"},
        },
        {
            "text": "Điều 23. Giảng viên chính",
            "meta": {"source": "cd.docx", "article_number": "23", "role": "giang_vien", "rank": "chinh"},
        },
    ]

    results = pipeline_executor.hybrid_search(
        "So sánh Giảng viên chính và Nghiên cứu viên chính",
        index=None,
        bm25=None,
        chunks=chunks,
        emb_model=None,
        top_k=2,
        pool=2,
        use_parallel=True,
        query_embedding=np.array([1.0, 0.0], dtype=np.float32),
    )
    assert [r["meta"]["role"] for r in results] == ["nghien_cuu", "giang_vien"]


def test_hybrid_search_caps_subchunks_per_article_with_overflow_fallback(monkeypatch):
    from core import cache, pipeline_executor

    class _DummyCache:
        supports_model_id = False

        def get(self, *args, **kwargs):
            return None

        def put(self, *args, **kwargs):
            return None

    monkeypatch.setattr(cache, "get_embedding_cache", lambda: _DummyCache())
    # Four sub-chunks of Điều 9 dominate raw ranks ahead of Điều 11 and Điều 15.
    fa_map = {0: 0.95, 1: 0.94, 2: 0.93, 3: 0.92, 4: 0.80, 5: 0.79}
    bm_map = {0: 10.0, 1: 9.5, 2: 9.0, 3: 8.5, 4: 7.0, 5: 6.5}
    monkeypatch.setattr(
        pipeline_executor,
        "parallel_search_sync",
        lambda **kwargs: (fa_map, bm_map),
    )

    chunks = [
        {"text": f"sub {i}", "meta": {"source": "C:\\kb\\doc.docx", "article_number": "9", "chunk_index": i}}
        for i in range(4)
    ] + [
        {"text": "d11", "meta": {"source": "/kb/doc.docx", "article_number": "11", "chunk_index": 0}},
        {"text": "d15", "meta": {"source": "/kb/doc.docx", "article_number": "15", "chunk_index": 0}},
    ]

    top4 = pipeline_executor.hybrid_search(
        "Quy định đào tạo",
        index=None,
        bm25=None,
        chunks=chunks,
        emb_model=None,
        top_k=4,
        pool=6,
        use_parallel=True,
        query_embedding=np.array([1.0, 0.0], dtype=np.float32),
    )
    art_nums = [r["meta"]["article_number"] for r in top4]
    assert art_nums.count("9") == 2
    assert "11" in art_nums and "15" in art_nums

    # Overflow fallback fills remaining slots when fewer than top_k pass the cap.
    top6 = pipeline_executor.hybrid_search(
        "Quy định đào tạo",
        index=None,
        bm25=None,
        chunks=chunks,
        emb_model=None,
        top_k=6,
        pool=6,
        use_parallel=True,
        query_embedding=np.array([1.0, 0.0], dtype=np.float32),
    )
    assert len(top6) == 6
    assert [r["meta"]["article_number"] for r in top6].count("9") == 4


def test_query_aware_parent_child_prefers_concrete_chunks_over_boilerplate():
    header = "Điều 12. Nghiên cứu viên cao cấp"
    sib0 = {
        "text": (
            f"{header}\n1. Yêu cầu về phẩm chất và năng lực\n"
            + ("Phẩm chất chính trị đạo đức tốt. " * 22)
        ),
        "meta": {"source": "cd.docx", "article_number": "12", "chunk_index": 0, "chunk_type": "article"},
    }
    sib1 = {
        "text": (
            f"{header}\n(tiếp)\n2. Điều kiện cần có\n"
            "a) Bằng cấp tiến sĩ. " + ("Nội dung điều kiện chung. " * 20)
        ),
        "meta": {"source": "cd.docx", "article_number": "12", "chunk_index": 1, "chunk_type": "article"},
    }
    sib2 = {
        "text": (
            f"{header}\n(tiếp)\nTrình độ ngoại ngữ bậc 4 trở lên. "
            + ("Quy định khung năng lực ngoại ngữ. " * 20)
        ),
        "meta": {"source": "cd.docx", "article_number": "12", "chunk_index": 2, "chunk_type": "article"},
    }
    sib3 = {
        "text": (
            f"{header}\n(tiếp)\nCông bố bài báo ISI và đạt tối thiểu 6,0 điểm quy đổi. "
            "Nghiên cứu viên chính là 4,5 điểm. " + ("Chi tiết tính điểm khoa học. " * 18)
        ),
        "meta": {"source": "cd.docx", "article_number": "12", "chunk_index": 3, "chunk_type": "article"},
    }
    all_chunks = [sib0, sib1, sib2, sib3]
    expanded = expand_to_parent_articles(
        [copy.deepcopy(sib1)],
        all_chunks,
        max_passage_chars=2400,
        max_total_chars=6000,
        max_siblings_per_article=3,
        query="Điều kiện ngoại ngữ bậc 4, bài báo ISI và 6,0 điểm quy đổi là gì?",
    )
    out = expanded[0]
    assert 0 not in out["meta"]["expanded_chunk_indices"]
    assert 2 in out["meta"]["expanded_chunk_indices"]
    assert 3 in out["meta"]["expanded_chunk_indices"]
    assert "bậc 4" in out["text"]
    assert "ISI" in out["text"]
    assert "6,0 điểm" in out["text"]
    assert "4,5 điểm" in out["text"]


def test_fast_path_floor_is_0_20_and_top1_stays_high():
    cands = [
        {
            "text": "top",
            "meta": {"source": "a.docx"},
            "rrf_score": 0.030,
            "_hybrid_signals": {"rrf_score": 0.030, "faiss_score": 0.90},
        },
        {
            "text": "tail",
            "meta": {"source": "b.docx"},
            "rrf_score": 0.002,
            "_hybrid_signals": {"rrf_score": 0.002, "faiss_score": 0.50},
        },
    ]
    out = apply_fast_path_scores(cands, top_k=2, reason="dominant_dual_agreement")
    assert out[0]["rerank_score"] >= 0.85
    assert out[1]["rerank_score"] == 0.2


def test_kept_items_out_aligns_citations_end_to_end(monkeypatch):
    monkeypatch.setattr("core.search._should_skip_for_query", lambda text, _q: "DROP" in text)
    items = [
        {"meta": {"source": "a.txt", "article": "Điều 1"}, "text": "DROP one"},
        {"meta": {"source": "b.txt", "article": "Điều 2"}, "text": "Keep alpha"},
        {"meta": {"source": "c.txt", "article": "Điều 3"}, "text": "DROP two"},
        {"meta": {"source": "d.txt", "article": "Điều 4"}, "text": "Keep beta"},
    ]
    kept: list[dict] = []
    ctx = format_context_with_token_limit(
        items, max_tokens=2000, query="q", kept_items_out=kept
    )
    assert "[1] Điều 2" in ctx and "[2] Điều 4" in ctx
    assert [it["meta"]["article"] for it in kept] == ["Điều 2", "Điều 4"]

    ctx2, kept2 = format_context_with_kept(
        format_context_with_token_limit,
        items,
        max_tokens=2000,
        max_passages=5,
        query="q",
    )
    assert ctx2 == ctx
    assert [it["meta"]["article"] for it in kept2] == ["Điều 2", "Điều 4"]

    # Legacy stub accepting **kw without populating kept_items_out keeps sliced items
    stub_ctx, stub_kept = format_context_with_kept(
        lambda seq, **kw: "formatted",
        items,
        max_tokens=2000,
        max_passages=2,
        query="q",
    )
    assert stub_ctx == "formatted"
    assert len(stub_kept) == 2

    # Ensure _do_retrieval passes query to expander and aligns returned ctx_items
    from routes import ask_pipeline

    class _Logger:
        def start_timer(self, *a, **k): pass
        def end_timer(self, *a, **k): return 0.01
        def retrieval_performance(self, *a, **k): pass
        def info(self, *a, **k): pass

    scored_items = [
        {**it, "rerank_score": 0.95 - idx * 0.02}
        for idx, it in enumerate(items)
    ]
    state = types.SimpleNamespace(
        rag_logger=_Logger(),
        normalize_text=lambda x: x,
        hybrid_pool=None,
        get_index=lambda kb: (None, scored_items, None),
        hybrid_search=lambda *a, **k: list(scored_items),
        filter_context_by_query_intent=lambda q, seq: (seq, []),
        format_context=format_context_with_token_limit,
        current_llm_path="",
    )
    monkeypatch.setattr(
        "core.query.get_intent_aware_config",
        lambda q, cls=None: {"top_k": 4, "alpha": 0.65, "intent": "general", "complexity": "simple"},
    )
    req = types.SimpleNamespace(
        question="q", kb="default", top_k=7, multi_hop=False, use_reranker=False, llm_model=None
    )
    _, _, _, _, out_items, out_ctx, _, _, _ = ask_pipeline._do_retrieval(
        req, state, emb_model=None, llm=None, debug_session_id="dbg"
    )
    assert req.top_k == 7
    assert "[1] Điều 2" in out_ctx and "[2] Điều 4" in out_ctx
    assert [it["meta"]["article"] for it in out_items] == ["Điều 2", "Điều 4"]


def test_offline_bm25s_68_case_benchmark_hits_accuracy_targets():
    from scripts import benchmark_v7

    catalog = benchmark_v7.load_catalog(benchmark_v7.DEFAULT_CATALOG)
    assert len(catalog) == 68
    stores = {}
    for kb in sorted({c["kb"] for c in catalog}):
        stores[kb] = benchmark_v7._build_offline_kb_store(kb)
    runner = benchmark_v7._make_offline_runner("hybrid_fast_path", stores, top_k=5)
    prof = benchmark_v7._evaluate_profile("hybrid_fast_path", catalog, runner)
    summary = prof["summary"]
    assert summary["errors"] == 0
    assert summary["article_hit"] >= 0.94, f"article_hit={summary['article_hit']}"
    assert summary["mrr"] >= 0.85, f"mrr={summary['mrr']}"
    assert summary["must_contain_pass"] >= 0.88, f"must_contain_pass={summary['must_contain_pass']}"
