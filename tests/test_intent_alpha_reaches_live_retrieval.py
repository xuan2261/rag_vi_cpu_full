"""Phase 07 M1 — per-query fusion alpha must reach the LIVE retrieval path.

The live /ask path is: _do_retrieval -> state.hybrid_search(...). Previously
get_pipeline_config returned no `alpha` key and _do_retrieval called
hybrid_search WITHOUT alpha, so the tuned fusion weight never varied per query.
These tests pin the CALL SITE (the kwargs of state.hybrid_search), so editing
the dead core.search.calculate_hybrid_score helper cannot satisfy them.
"""
from __future__ import annotations

import types

import pytest


class TestPipelineConfigAlpha:
    def test_pipeline_config_includes_alpha(self):
        from core.query import get_pipeline_config

        cfg = get_pipeline_config("Giảng viên cần bằng gì?")
        assert "alpha" in cfg, "get_pipeline_config must carry an alpha key"
        assert isinstance(cfg["alpha"], (int, float))
        assert 0.0 <= cfg["alpha"] <= 1.0

    def test_alpha_varies_by_complexity(self):
        from core.query import get_pipeline_config

        simple = get_pipeline_config("Học phí bao nhiêu?")
        complex_q = get_pipeline_config(
            "So sánh quy chế đào tạo đại học chính quy và vừa làm vừa học "
            "về điều kiện tốt nghiệp và xét học vụ"
        )
        # The two complexity branches must map to different alpha values
        # (otherwise the per-query tuning is still a no-op).
        assert simple["alpha"] != complex_q["alpha"]


class TestAlphaForwardedToHybridSearch:
    def test_do_retrieval_forwards_alpha_to_hybrid_search(self, monkeypatch):
        from routes import ask_pipeline

        captured = {}

        class _Logger:
            def start_timer(self, *a, **k): pass
            def end_timer(self, *a, **k): return 0.1
            def retrieval_performance(self, *a, **k): pass
            def info(self, *a, **k): pass

        def fake_hybrid_search(q, index, bm25, chunks, emb, *, top_k, pool,
                               session_id, alpha=None, **kw):
            captured["alpha"] = alpha
            return []

        state = types.SimpleNamespace()
        state.rag_logger = _Logger()
        state.normalize_text = lambda x: x
        state.hybrid_pool = None
        state.get_index = lambda kb: (None, None, None)
        state.hybrid_search = fake_hybrid_search
        state.filter_context_by_query_intent = lambda q, items: (items, [])
        state.format_context = lambda items, **kw: ("", list(items))
        state.current_llm_path = ""

        req = types.SimpleNamespace(
            question="Học phí bao nhiêu?", kb="default", top_k=3,
            multi_hop=False, use_reranker=False, llm_model=None,
        )

        ask_pipeline._do_retrieval(req, state, emb_model=None, llm=None,
                                   debug_session_id="dbg")

        from core.query import get_pipeline_config
        expected = get_pipeline_config(req.question)["alpha"]
        assert captured.get("alpha") is not None, (
            "hybrid_search was called WITHOUT alpha — live path still no-ops"
        )
        assert captured["alpha"] == expected, (
            f"forwarded alpha {captured['alpha']} != pipe_cfg alpha {expected}"
        )

    def test_production_retrieval_wrapper_accepts_alpha_kwargs(self, monkeypatch):
        from core.config_values import get_config
        from core import pipeline_executor

        captured = {}

        def fake_hybrid_search(query, index, bm25, chunks, emb_model, **kwargs):
            captured.update(kwargs)
            return []

        config = get_config()
        monkeypatch.setattr(config, "USE_RAG_FUSION", False, raising=False)
        monkeypatch.setattr(pipeline_executor, "hybrid_search", fake_hybrid_search)

        result = pipeline_executor.retrieval_with_fusion(
            "Điều kiện học viên thi lại là gì?",
            index=None,
            bm25=None,
            chunks=[],
            emb_model=None,
            top_k=5,
            pool=20,
            alpha=0.7,
            bm25_boost=0.75,
            session_id="dbg",
        )

        assert result == []
        assert captured["alpha"] == 0.7
        assert captured["bm25_boost"] == 0.75
        assert captured["pool"] == 20
