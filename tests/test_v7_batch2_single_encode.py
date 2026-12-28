"""Tests for v7 Batch 2 single-encode query embedding reuse and /ask/stream caching."""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import cache as cache_mod
from core import kb_resolver
from core import pipeline_executor
from core import qa as qa_mod
from core.config_values import get_config
from routes import ask as ask_mod
from routes import ask_routing
from routes import retrieval_retry


class _SpyEmbedding:
    """Embedding model spy that records every .encode() call."""

    def __init__(self, vec=(1.0, 0.0, 0.0, 0.0)):
        self._vec = np.asarray(vec, dtype=np.float32)
        self._vec = self._vec / np.linalg.norm(self._vec)
        self.calls: list[tuple] = []

    def encode(self, texts, normalize_embeddings=False, show_progress_bar=False):
        self.calls.append((texts, normalize_embeddings))
        if isinstance(texts, str):
            return self._vec.copy()
        return np.vstack([self._vec.copy() for _ in texts])

    def reset_calls(self):
        self.calls.clear()


class _FakeFaissIndex:
    def search(self, q_emb, k):
        assert q_emb.ndim == 2 and q_emb.shape[0] == 1
        scores = np.array([[0.95] + [0.0] * max(0, k - 1)], dtype=np.float32)[:, :k]
        ids = np.array([[0] + [-1] * max(0, k - 1)], dtype=np.int64)[:, :k]
        return scores, ids


class _FakeBM25:
    def get_scores(self, tokens):
        return np.array([1.5], dtype=np.float32)


class _DummyLogger:
    def start_timer(self, *a, **k):
        pass

    def end_timer(self, *a, **k):
        return 0.01

    def info(self, *a, **k):
        pass

    def warning(self, *a, **k):
        pass

    def error(self, *a, **k):
        pass

    def debug(self, *a, **k):
        pass

    def step_debugging(self, *a, **k):
        pass

    def retrieval_performance(self, *a, **k):
        pass

    def timing_benchmark(self, *a, **k):
        pass

    def llm_generation(self, *a, **k):
        pass

    def track_metric(self, *a, **k):
        pass

    def get_system_info(self):
        return {"cpu_percent": 1.0, "memory_percent": 1.0}


class _DummyDebugger:
    def start_session(self):
        return "dbg-1"

    def end_session(self, *a, **k):
        return types.SimpleNamespace(summary="ok")

    def breakpoint(self, *a, **k):
        pass


class _DummyTracker:
    def register_model(self, *a, **k):
        return "m-1"

    def start_session(self, *a, **k):
        return "s-1"

    def end_session(self, *a, **k):
        pass


def _make_fake_router(kb_name="daotao"):
    from core.kb_router import CandidateScore, RoutingDecision, RoutingMode

    class _Router:
        def route(self, query, query_embedding=None):
            assert query_embedding is not None
            return RoutingDecision(
                kb_name=kb_name,
                mode=RoutingMode.SILENT,
                confidence=0.9,
                top1_sim=0.9,
                margin=0.4,
                top3_candidates=[CandidateScore(kb_name, 0.9)],
            )

    return _Router()


def _parse_sse_events(text: str) -> list[dict]:
    events = []
    for block in text.split("\n\n"):
        line = block.strip()
        if line.startswith("data: "):
            events.append(json.loads(line[len("data: "):]))
    return events


def _make_stream_app_state(emb_model, llm, conv_manager, kb_router=None):
    chunks = [
        {
            "text": "Điều 1. Quy định về đào tạo đại học.",
            "meta": {"source": "quyche.docx", "article": "Điều 1"},
            "score": 0.95,
        }
    ]

    def _try_canon(q_text, emb, query_embedding=None):
        assert query_embedding is not None
        return None

    return types.SimpleNamespace(
        rag_logger=_DummyLogger(),
        rag_debugger=_DummyDebugger(),
        model_tracker=_DummyTracker(),
        current_llm_path="llm-test.gguf",
        current_emb_path="emb-test",
        strict_mode=False,
        hybrid_pool=10,
        normalize_text=lambda s: s.strip(),
        clean_response_text=lambda s, **k: s,
        nice_title=lambda s: s,
        get_emb=lambda *a, **k: emb_model,
        get_llm=lambda *a, **k: llm,
        get_kb_version=lambda kb: "v1",
        get_index=lambda kb: (_FakeFaissIndex(), chunks, _FakeBM25()),
        hybrid_search=pipeline_executor.hybrid_search,
        rerank_passages=lambda q, items, **k: items,
        reorder_context=lambda items: items,
        filter_context_by_query_intent=lambda q, items: (items, []),
        format_context=lambda items, **k: "[1] Điều 1. Quy định về đào tạo đại học.",
        multi_hop_context=lambda *a, **k: chunks,
        try_canonical_answer=_try_canon,
        conversation_manager=conv_manager,
        kb_router=kb_router,
        chitchat_gate=None,
        session_kb_store=None,
    )


def _setup_test_env(monkeypatch):
    cache_mod.reset_all_caches()
    qa_mod._reset_canonical_cache()
    cfg = get_config()
    monkeypatch.setattr(cfg, "USE_PARALLEL_SEARCH", False, raising=False)
    monkeypatch.setattr(cfg, "RETRIEVAL_RETRY_ENABLED", False, raising=False)
    monkeypatch.setattr(cfg, "ADAPTIVE_RETRIEVAL", False, raising=False)
    monkeypatch.setattr(ask_mod, "_acquire_rate_limit_sync", lambda *a, **k: None)
    monkeypatch.setattr(ask_mod, "_classify_safe", lambda q: None)
    monkeypatch.setattr(
        ask_mod,
        "validate_response_with_feedback",
        lambda ans, **k: (
            ans,
            {"attempted": False, "final_action": "keep", "reasons": [], "grounded": True},
        ),
    )


def test_ask_full_cache_miss_with_auto_routing_encodes_exactly_once(monkeypatch, tmp_path):
    """Full /ask cache-miss flow (auto routing + semantic cache + canonical QA + hybrid search + put) encodes ONCE."""
    _setup_test_env(monkeypatch)
    spy_emb = _SpyEmbedding(vec=(1.0, 0.0, 0.0, 0.0))

    # Pre-create & pre-warm canonical CSV so corpus encoding isn't counted as a query encode.
    canon_csv = tmp_path / "canon.csv"
    canon_csv.write_text("question,answer\nCâu hỏi khác?,Trả lời khác\n", encoding="utf-8")
    corpus_emb = _SpyEmbedding(vec=(0.0, 1.0, 0.0, 0.0))
    qa_mod._load_canonical_encodings(canon_csv, corpus_emb)
    cfg = get_config()
    monkeypatch.setattr(cfg, "CANON_QA", canon_csv, raising=False)

    # Pre-populate semantic cache with a dissimilar entry so Tier 2 runs on miss.
    rag_cache = cache_mod.get_cache(embedding_model=spy_emb, semantic_threshold=0.95)
    rag_cache.put(
        query="Câu hỏi không liên quan",
        response={"answer": "old", "citations": [], "mode": "rag"},
        kb="daotao",
        kb_version="v1",
        cache_scope="llm-test.gguf|emb-test|True|False|False|5|False|False",
        query_embedding=np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32),
    )
    spy_emb.reset_calls()

    fake_llm = MagicMock()
    fake_llm.create_chat_completion.return_value = {
        "choices": [{"message": {"content": "Trả lời từ LLM [1]"}}],
        "usage": {"total_tokens": 12},
    }
    conv = MagicMock()
    conv.get_session.return_value = None

    state = _make_stream_app_state(
        spy_emb, fake_llm, conv, kb_router=_make_fake_router("daotao")
    )
    state.try_canonical_answer = pipeline_executor.try_canonical_answer
    monkeypatch.setattr(ask_mod, "get_app_state", lambda: state)
    monkeypatch.setattr(
        ask_mod,
        "_build_prompts",
        lambda req, *a, **k: ("sys", "user", None),
    )
    monkeypatch.setattr("routes.ask_routing._record_event", lambda *a, **k: None)

    req = ask_mod.AskReq(
        question="Điều 1 quy định những gì?",
        kb="auto",
        use_reranker=False,
    )
    resp = ask_mod.api_ask(req, MagicMock())
    assert resp["mode"] == "rag"
    assert resp["kb"] == "daotao"
    assert len(spy_emb.calls) == 1, f"Expected exactly 1 encode call, got {spy_emb.calls}"
    assert spy_emb.calls[0][1] is True  # normalize_embeddings=True

    # Subsequent identical request hits exact cache with ZERO encodes and ZERO LLM calls.
    spy_emb.reset_calls()
    fake_llm.create_chat_completion.reset_mock()
    req2 = ask_mod.AskReq(
        question="Điều 1 quy định những gì?",
        kb="daotao",
        use_reranker=False,
    )
    resp2 = ask_mod.api_ask(req2, MagicMock())
    assert resp2["cache_hit"] == "exact"
    assert len(spy_emb.calls) == 0
    fake_llm.create_chat_completion.assert_not_called()


def test_ask_stream_caches_single_turn_and_bypasses_multiturn(monkeypatch):
    """/ask/stream caches single-turn responses (stripped of session_id/debug), hits exact with 0 LLM/0 encode, and bypasses multi-turn."""
    _setup_test_env(monkeypatch)
    spy_emb = _SpyEmbedding(vec=(0.0, 0.0, 1.0, 0.0))

    llm_calls = {"count": 0}

    class _StreamingFakeLLM:
        def create_chat_completion(self, **kwargs):
            llm_calls["count"] += 1
            return iter([
                {"choices": [{"delta": {"content": "Xin chào từ stream [1]"}}]},
            ])

    fake_session = types.SimpleNamespace(
        session_id="sess-fresh",
        add_exchange=lambda q, a: None,
    )
    conv = MagicMock()
    conv.get_session.return_value = types.SimpleNamespace(messages=[])

    state = _make_stream_app_state(spy_emb, _StreamingFakeLLM(), conv)
    monkeypatch.setattr(ask_mod, "get_app_state", lambda: state)
    monkeypatch.setattr("routes.ask_streaming_handler.get_app_state", lambda: state)
    monkeypatch.setattr(
        "routes.ask_streaming_handler.validate_response_with_feedback",
        lambda ans, *a, **k: (
            ans,
            {"attempted": False, "final_action": "keep", "reasons": [], "grounded": True},
        ),
    )
    monkeypatch.setattr(
        ask_mod,
        "_build_prompts",
        lambda req, *a, **k: ("sys", "user", fake_session),
    )

    from core import sse_concurrency
    sse_concurrency._reset()

    app = FastAPI()
    app.include_router(ask_mod.router)
    client = TestClient(app)

    # 1. First single-turn stream request (fresh session, include_debug=True)
    r1 = client.post(
        "/ask/stream",
        json={
            "question": "Quy định đào tạo thế nào?",
            "kb": "daotao",
            "use_reranker": False,
            "include_debug": True,
            "session_id": "sess-fresh",
        },
    )
    assert r1.status_code == 200
    events1 = _parse_sse_events(r1.text)
    complete1 = [e for e in events1 if e["type"] == "complete"][-1]["data"]
    assert complete1["session_id"] == "sess-fresh"
    assert "debug" in complete1
    assert llm_calls["count"] == 1
    assert len(spy_emb.calls) == 1

    # Verify cached entry strips session_id and debug.
    rag_cache = cache_mod.get_cache()
    assert len(rag_cache._exact_cache) == 1
    stored_entry = next(iter(rag_cache._exact_cache.values()))
    assert "session_id" not in stored_entry.response
    assert "debug" not in stored_entry.response

    # 2. Second identical single-turn request -> exact cache hit, 0 LLM calls, 0 encodes!
    spy_emb.reset_calls()
    llm_calls["count"] = 0
    r2 = client.post(
        "/ask/stream",
        json={
            "question": "Quy định đào tạo thế nào?",
            "kb": "daotao",
            "use_reranker": False,
        },
    )
    assert r2.status_code == 200
    events2 = _parse_sse_events(r2.text)
    complete2 = [e for e in events2 if e["type"] == "complete"][-1]["data"]
    assert complete2["cache_hit"] == "exact"
    assert complete2["metrics"]["cache_type"] == "exact"
    assert "session_id" not in complete2
    assert "debug" not in complete2
    assert llm_calls["count"] == 0
    assert len(spy_emb.calls) == 0

    # 3. Multi-turn request with prior history -> bypasses cache read & write.
    conv.get_session.return_value = types.SimpleNamespace(
        messages=[{"role": "user", "content": "hi"}]
    )
    spy_emb.reset_calls()
    llm_calls["count"] = 0
    r3 = client.post(
        "/ask/stream",
        json={
            "question": "Quy định đào tạo thế nào?",
            "kb": "daotao",
            "use_reranker": False,
            "session_id": "sess-with-history",
        },
    )
    assert r3.status_code == 200
    events3 = _parse_sse_events(r3.text)
    complete3 = [e for e in events3 if e["type"] == "complete"][-1]["data"]
    assert "cache_hit" not in complete3
    assert llm_calls["count"] == 1
    assert len(rag_cache._exact_cache) == 1

    sse_concurrency._reset()


def test_unit_single_encode_contracts(monkeypatch, tmp_path):
    """Verify individual component contracts for precomputed query_embedding."""
    # RAGCache exact hit = 0 encodes; semantic uses query_embedding / lazy embedding_fn
    spy = _SpyEmbedding(vec=(1.0, 0.0))
    c = cache_mod.RAGCache(max_entries=10, semantic_threshold=0.9, embedding_model=spy)
    c.put("q1", {"answer": "a1"}, "kb", "v1", query_embedding=np.array([[1.0, 0.0]], dtype=np.float32))
    assert len(spy.calls) == 0
    assert c.get("q1", "kb", "v1")[1] == "exact"
    assert len(spy.calls) == 0
    fn_calls = {"n": 0}

    def _lazy():
        fn_calls["n"] += 1
        return np.array([1.0, 0.0], dtype=np.float32)

    assert c.get("cho hỏi q1", "kb", "v1", embedding_fn=_lazy)[1] == "semantic"
    assert fn_calls["n"] == 1
    assert len(spy.calls) == 0

    # core.qa.try_canonical_answer with query_embedding skips query encode
    canon_csv = tmp_path / "c.csv"
    canon_csv.write_text("question,answer\nHọc phí?\n,5 triệu\n".replace("\n,", ","), encoding="utf-8")
    qa_mod._reset_canonical_cache()
    qa_mod._load_canonical_encodings(canon_csv, spy)
    spy.reset_calls()
    ans = qa_mod.try_canonical_answer("Học phí?", spy, canon_csv, query_embedding=np.array([1.0, 0.0]))
    assert ans == "5 triệu [Q&A chuẩn]"
    assert len(spy.calls) == 0

    # kb_resolver._encode_query falls back on TypeError when normalize_embeddings unsupported
    class _NoNormEmb:
        def encode(self, text):
            return [0.6, 0.8]

    vec = kb_resolver._encode_query(_NoNormEmb(), "hello")
    assert vec.shape == (2,) and vec.dtype == np.float32

    # resolve_kb skips encoding when query_embedding is provided
    spy.reset_calls()
    dec = kb_resolver.resolve_kb(
        query="hello",
        requested_kb="auto",
        session_id=None,
        kb_router=_make_fake_router("kb1"),
        chitchat_gate=None,
        session_kb_store=None,
        embedding=spy,
        query_embedding=np.array([1.0, 0.0], dtype=np.float32),
    )
    assert dec.kb_name == "kb1"
    assert len(spy.calls) == 0

    # maybe_resolve_auto_kb forwards and returns query_embedding
    outcome = ask_routing.maybe_resolve_auto_kb(
        types.SimpleNamespace(kb="auto", question="hello", session_id=None),
        types.SimpleNamespace(kb_router=_make_fake_router("kb1"), get_emb=lambda: spy),
        query_embedding=np.array([1.0, 0.0], dtype=np.float32),
    )
    assert outcome.query_embedding is not None
    assert len(spy.calls) == 0

    # _call_hybrid_search omits query_embedding for fixed-signature test fakes
    def _fixed(q):
        return q

    assert retrieval_retry._call_hybrid_search(_fixed, "hi", query_embedding=np.array([1.0])) == "hi"

    # pipeline_executor sequential BM25 path uses core.bm25_index.search_bm25 when present
    fake_bm25_mod = types.ModuleType("core.bm25_index")
    called = {}

    def _search_bm25(bm25_obj, query, effective_pool):
        called["args"] = (bm25_obj, query, effective_pool)
        return {0: 2.0}

    fake_bm25_mod.search_bm25 = _search_bm25
    monkeypatch.setitem(sys.modules, "core.bm25_index", fake_bm25_mod)
    cache_mod.reset_all_caches()
    chunks = [{"text": "Điều 1", "meta": {"source": "a.docx"}}]
    items = pipeline_executor.hybrid_search(
        "Điều 1", _FakeFaissIndex(), _FakeBM25(), chunks, spy,
        top_k=1, pool=5, use_parallel=False, query_embedding=np.array([1.0, 0.0], dtype=np.float32),
    )
    assert len(items) == 1
    assert called["args"][2] == 1
    assert len(spy.calls) == 0
