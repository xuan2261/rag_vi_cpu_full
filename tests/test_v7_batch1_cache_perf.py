"""Focused unit tests for Batch 1 (w2-cache-perf):
- 8 GB RAM Windows LAN config defaults & MODEL_PROFILES
- LAN cache scope isolation, defense-in-depth scrub, fallback eviction cap
- EmbeddingCache / RerankCache model_id isolation
- ModelInitializer LLM inference lock, loaded helpers, warmup, raise_on_error
- ModelPerformanceTracker register_model skip-save & end_session race safety
- routes/ask.py session_id scrub, scope, multi-turn bypass, LLM lock
- routes/models.py /models/change reranker failure returns 500 without persisting
- index_and_run.py DOCX table extraction, preload skip, safe port check
"""

from __future__ import annotations

import os
import socket
import sys
import tempfile
import threading
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest


def test_config_8gb_lan_defaults_and_profiles():
    from core.config_values import DEFAULT_CTX_LEN, RAGConfig

    assert DEFAULT_CTX_LEN == 4096

    keys = [
        "CTX_LEN",
        "LLM_N_BATCH",
        "LLM_USE_MLOCK",
        "HYBRID_ALPHA",
        "BM25_BOOST",
        "CACHE_MAX_ENTRIES",
        "CACHE_EMBEDDING_SIZE",
        "CACHE_RERANK_SIZE",
        "RERANKER_MAX_CANDIDATES",
        "MAX_CONTEXT_TOKENS",
    ]
    clean_env = {k: v for k, v in os.environ.items() if k not in keys}
    RAGConfig.reset()
    try:
        with patch.dict(os.environ, clean_env, clear=True), patch(
            "core.config_values.load_dotenv"
        ):
            cfg = RAGConfig()
            assert cfg.CTX_LEN == 4096
            assert cfg.LLM_N_BATCH == 512
            assert cfg.LLM_USE_MLOCK is False
            assert cfg.HYBRID_ALPHA == pytest.approx(0.65)
            assert cfg.BM25_BOOST == pytest.approx(1.0)
            assert cfg.CACHE_MAX_ENTRIES == 500
            assert cfg.CACHE_EMBEDDING_SIZE == 2000
            assert cfg.CACHE_RERANK_SIZE == 5000
            assert cfg.RERANKER_MAX_CANDIDATES == 10
            assert cfg.MAX_CONTEXT_TOKENS == 2048

            assert cfg.MODEL_PROFILES["arcee-vylinh"]["max_context_tokens"] == 1500
            assert cfg.MODEL_PROFILES["arcee-vylinh"]["max_passages"] == 4
            assert cfg.MODEL_PROFILES["vi-qwen2"]["max_context_tokens"] == 1500
            assert cfg.MODEL_PROFILES["vi-qwen2"]["max_passages"] == 4

            q3 = cfg.MODEL_PROFILES["qwen3"]
            assert q3["temperature"] == pytest.approx(0.2)
            assert q3["max_tokens"] == 1024
            assert q3["max_context_tokens"] == 1400
            assert q3["max_passages"] == 4
            assert q3["strip_thinking"] is True
            assert q3["system_prompt_file"] == "system_prompt_qwen3.txt"

            assert cfg.get_context_budget_for_model("")["max_context_tokens"] == 2048
    finally:
        RAGConfig.reset()


def test_rag_cache_scope_isolation_and_scrub():
    from core.cache import RAGCache

    mock_emb = MagicMock()
    vec = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    mock_emb.encode.return_value = vec

    cache = RAGCache(
        max_entries=10, semantic_threshold=0.8, embedding_model=mock_emb, enabled=True
    )

    payload = {"answer": "resp-a", "session_id": "secret-sid", "debug": {"x": 1}}
    cache.put("cau hoi", payload, "kb1", "v1", cache_scope="modelA|opts1")

    # Caller dict must not be mutated
    assert payload["session_id"] == "secret-sid"
    assert payload["debug"] == {"x": 1}

    # Exact hit with matching scope scrubs session_id and debug
    hit, kind = cache.get("cau hoi", "kb1", "v1", cache_scope="modelA|opts1")
    assert kind == "exact"
    assert hit == {"answer": "resp-a"}
    assert "session_id" not in hit
    assert "debug" not in hit

    # Exact AND semantic must miss when scope differs
    miss, kind = cache.get("cau hoi", "kb1", "v1", cache_scope="modelB|opts2")
    assert miss is None
    assert kind == "miss"

    # Similar query with matching scope hits semantic cache
    sem_hit, sem_kind = cache.get(
        "cho toi cau hoi", "kb1", "v1", cache_scope="modelA|opts1"
    )
    assert sem_kind == "semantic"
    assert sem_hit == {"answer": "resp-a"}

    # Similar query with different scope must miss semantic cache
    sem_miss, sem_miss_kind = cache.get(
        "cho toi cau hoi", "kb1", "v1", cache_scope="modelB|opts2"
    )
    assert sem_miss is None
    assert sem_miss_kind == "miss"


def test_rag_cache_fallback_dict_enforces_max_entries(monkeypatch):
    import core.cache as cache_mod

    monkeypatch.setattr(cache_mod, "TTLCache", None)
    cache = cache_mod.RAGCache(max_entries=3, ttl_seconds=60, enabled=True)

    for i in range(5):
        cache.put(f"q{i}", {"answer": f"a{i}"}, "kb1", "v1", cache_scope="s")

    assert len(cache._exact_cache) == 3
    assert cache.get("q0", "kb1", "v1", cache_scope="s")[0] is None
    assert cache.get("q1", "kb1", "v1", cache_scope="s")[0] is None
    assert cache.get("q4", "kb1", "v1", cache_scope="s")[0] == {"answer": "a4"}


def test_embedding_and_rerank_cache_model_id_isolation():
    from core.embedding_rerank_cache import EmbeddingCache, RerankCache

    assert EmbeddingCache.supports_model_id is True
    assert RerankCache.supports_model_id is True

    ec = EmbeddingCache(maxsize=10)
    v1 = np.array([1.0, 2.0], dtype=np.float32)
    v2 = np.array([3.0, 4.0], dtype=np.float32)
    ec.put("xin chao", v1, model_id="emb-a")
    ec.put("xin chao", v2, model_id="emb-b")

    assert np.array_equal(ec.get("xin chao", model_id="emb-a"), v1)
    assert np.array_equal(ec.get("xin chao", model_id="emb-b"), v2)
    assert ec.get("xin chao", model_id="emb-c") is None
    assert ec.get("xin chao") is None

    rc = RerankCache(maxsize=10, ttl_seconds=60)
    rc.put("q", "d1", 0.9, model_id="rr-a")
    rc.put("q", "d1", 0.1, model_id="rr-b")
    assert rc.get("q", "d1", model_id="rr-a") == pytest.approx(0.9)
    assert rc.get("q", "d1", model_id="rr-b") == pytest.approx(0.1)
    assert rc.get("q", "d1", model_id="rr-c") is None

    rc.batch_put("q2", ["d1", "d2"], [0.8, 0.2], model_id="rr-a")
    assert rc.batch_get("q2", ["d1", "d2"], model_id="rr-a") == {0: 0.8, 1: 0.2}
    assert rc.batch_get("q2", ["d1", "d2"], model_id="rr-b") == {}


def test_model_initializer_exports_and_raise_on_error(monkeypatch):
    import core.model_initializer as mi

    lock = mi.get_llm_inference_lock()
    assert isinstance(lock, type(threading.Lock()))
    assert mi.get_llm_inference_lock() is lock

    monkeypatch.setattr(mi, "_llm_cache", None)
    monkeypatch.setattr(mi, "_emb_cache", None)
    assert mi.is_llm_loaded() is False
    assert mi.is_emb_loaded() is False
    monkeypatch.setattr(mi, "_llm_cache", object())
    monkeypatch.setattr(mi, "_emb_cache", object())
    assert mi.is_llm_loaded() is True
    assert mi.is_emb_loaded() is True

    monkeypatch.setattr(mi, "_current_reranker_path", "/models/good")
    assert mi.get_current_reranker_path() == "/models/good"

    good = object()
    stub_cfg = types.SimpleNamespace(
        RERANKER_USE_GPU=False, RERANKER_USE_FP16=False, RERANKER_PATH="/models/good"
    )

    class _FailReranker:
        def __init__(self, model_path, **kwargs):
            raise RuntimeError("boom")

    monkeypatch.setattr(mi, "get_config", lambda: stub_cfg)
    monkeypatch.setattr(mi, "FlagReranker", _FailReranker)
    monkeypatch.setattr(mi, "_reranker_cache", good)
    monkeypatch.setattr(mi, "_current_reranker_path", "/models/good")

    with pytest.raises(RuntimeError, match="boom"):
        mi.load_reranker("/models/bad", raise_on_error=True)
    assert mi._reranker_cache is good
    assert mi._current_reranker_path == "/models/good"

    # Non-raising fallback keeps prior working reranker
    assert mi.load_reranker("/models/bad", raise_on_error=False) is good

    # Missing FlagEmbedding raises only when raise_on_error=True
    monkeypatch.setattr(mi, "FlagReranker", None)
    assert mi.load_reranker("/models/other", raise_on_error=False) is None
    with pytest.raises(RuntimeError, match="FlagEmbedding"):
        mi.load_reranker("/models/other", raise_on_error=True)


def test_model_initializer_warmup_is_short(monkeypatch, tmp_path):
    import core.model_initializer as mi

    gguf = tmp_path / "dummy.gguf"
    gguf.write_bytes(b"GGUF")

    calls = []

    class _FakeLlama:
        def __init__(self, **kwargs):
            pass

        def create_chat_completion(self, **kwargs):
            calls.append(kwargs)
            return {"choices": [{"message": {"content": "ok"}}]}

    fake_llama_mod = types.SimpleNamespace(Llama=_FakeLlama)
    fake_cfg = types.SimpleNamespace(
        LLM_MODELS_DIR=tmp_path,
        CTX_LEN=4096,
        N_GPU_LAYERS=0,
        N_THREADS=2,
        LLM_N_BATCH=512,
        LLM_USE_MMAP=True,
        LLM_USE_MLOCK=False,
        LLM_OFFLOAD_KVCACHE=False,
        LLM_KV_CACHE_TYPE="q8_0",
    )
    monkeypatch.setitem(sys.modules, "llama_cpp", fake_llama_mod)
    monkeypatch.setattr(mi, "get_config", lambda: fake_cfg)
    monkeypatch.setattr(mi, "_llm_cache", None)
    monkeypatch.setattr(mi, "_current_llm_path", "")
    monkeypatch.setattr(mi.model_tracker, "register_model", lambda info: "m1")
    monkeypatch.setattr(mi.model_tracker, "start_session", lambda *a, **k: "s1")
    monkeypatch.setattr(mi.model_tracker, "end_session", lambda *a, **k: {"response_time": 0.01})

    mi.load_llm(str(gguf))
    assert len(calls) == 1
    assert calls[0]["max_tokens"] == 4
    user_msg = calls[0]["messages"][1]["content"]
    assert len(user_msg) < 1000


def test_model_tracker_skip_redundant_save_and_end_session_race(tmp_path):
    from core.model_performance_tracker import ModelInfo, ModelPerformanceTracker

    tracker = ModelPerformanceTracker(data_file=str(tmp_path / "perf.json"))
    info = ModelInfo(name="m", path="/p/m.gguf", type="llm", size_bytes=123)

    save_calls = []
    orig_save = tracker.save_data

    def counting_save(force=False):
        save_calls.append(force)
        return orig_save(force=force)

    tracker.save_data = counting_save

    mid1 = tracker.register_model(info)
    mid2 = tracker.register_model(ModelInfo(name="m", path="/p/m.gguf", type="llm", size_bytes=123))
    assert mid1 == mid2
    assert save_calls == [True]

    # Different size triggers save
    tracker.register_model(ModelInfo(name="m", path="/p/m.gguf", type="llm", size_bytes=456))
    assert save_calls == [True, True]

    # Concurrent end_session race: exactly one thread records metrics, none raise
    sid = tracker.start_session(mid1, "inference", {})
    barrier = threading.Barrier(6)

    def finisher():
        barrier.wait()
        return tracker.end_session(sid, {"tokens_generated": 5})

    with ThreadPoolExecutor(max_workers=6) as ex:
        results = [f.result() for f in [ex.submit(finisher) for _ in range(6)]]

    non_empty = [r for r in results if r]
    assert len(non_empty) == 1
    assert tracker.benchmarks[mid1].total_requests == 1


def test_ask_cache_helpers_and_multiturn_bypass(monkeypatch):
    import routes.ask as ask_mod

    raw = {"answer": "ok", "session_id": "sid-1", "debug": {"a": 1}}
    assert "session_id" not in ask_mod._public_cached_response(raw)
    assert "debug" not in ask_mod._public_cached_response(raw)
    assert "session_id" not in ask_mod._cacheable_response(raw)
    assert "debug" not in ask_mod._cacheable_response(raw)

    req_a = ask_mod.AskReq(question="Hỏi gì đó", kb="daotao", top_k=5, use_hybrid=True)
    req_b = ask_mod.AskReq(question="Hỏi gì đó", kb="daotao", top_k=8, use_hybrid=True)
    state_a = types.SimpleNamespace(current_llm_path="llm1", current_emb_path="emb1", strict_mode=False)
    state_b = types.SimpleNamespace(current_llm_path="llm2", current_emb_path="emb1", strict_mode=False)

    assert ask_mod._build_cache_scope(req_a, state_a) != ask_mod._build_cache_scope(req_b, state_a)
    assert ask_mod._build_cache_scope(req_a, state_a) != ask_mod._build_cache_scope(req_a, state_b)

    # Full api_ask flow: multi-turn session bypasses cache read/write; standalone uses cache_scope + lock
    fake_cache = MagicMock()
    fake_cache.get.return_value = (None, "miss")
    monkeypatch.setattr(ask_mod, "get_cache", lambda *a, **k: fake_cache)
    monkeypatch.setattr(ask_mod, "_acquire_rate_limit_sync", lambda *a, **k: None)
    monkeypatch.setattr(
        ask_mod,
        "maybe_resolve_auto_kb",
        lambda *a, **k: types.SimpleNamespace(early_response=None, resolved_kb=None, routing_metadata=None),
    )

    lock_used = {"acquired": False}
    real_lock = threading.Lock()

    class _SpyLock:
        def __enter__(self):
            real_lock.acquire()
            lock_used["acquired"] = True
            return self

        def __exit__(self, *args):
            real_lock.release()

    monkeypatch.setattr(ask_mod, "get_llm_inference_lock", lambda: _SpyLock())
    monkeypatch.setattr(ask_mod, "_classify_safe", lambda q: None)
    monkeypatch.setattr(
        ask_mod,
        "_do_retrieval",
        lambda req, *a, **k: (
            req.question,
            None,
            [],
            None,
            [{"text": "Điều 1. Quy định.", "meta": {"source": "a.docx", "article": "Điều 1"}, "score": 0.9}],
            "[1] Điều 1. Quy định.",
            0.01,
            0.01,
            {"max_tokens": 200},
        ),
    )
    monkeypatch.setattr(
        ask_mod,
        "_build_prompts",
        lambda req, *a, **k: (
            "sys",
            "user",
            types.SimpleNamespace(session_id=req.session_id or "new-sid"),
        ),
    )
    monkeypatch.setattr(
        ask_mod,
        "validate_response_with_feedback",
        lambda ans, **k: (ans, {"attempted": False, "final_action": "keep", "reasons": [], "grounded": True}),
    )

    fake_llm = MagicMock()
    fake_llm.create_chat_completion.return_value = {
        "choices": [{"message": {"content": "Trả lời [1]"}}],
        "usage": {"total_tokens": 10},
    }
    fake_conv = MagicMock()
    fake_conv.get_session.return_value = types.SimpleNamespace(messages=[{"role": "user", "content": "hi"}])

    fake_state = types.SimpleNamespace(
        rag_logger=MagicMock(end_timer=lambda *a, **k: 0.05, get_system_info=lambda: {}),
        rag_debugger=MagicMock(start_session=lambda: "dbg1", end_session=lambda *a, **k: None),
        model_tracker=MagicMock(register_model=lambda i: "m1", start_session=lambda *a, **k: "s1"),
        current_llm_path="llm1",
        current_emb_path="emb1",
        strict_mode=False,
        normalize_text=lambda s: s,
        clean_response_text=lambda s, **k: s,
        nice_title=lambda s: s,
        get_emb=lambda *a, **k: object(),
        get_llm=lambda *a, **k: fake_llm,
        get_kb_version=lambda kb: "v1",
        try_canonical_answer=lambda *a, **k: None,
        conversation_manager=fake_conv,
    )
    monkeypatch.setattr(ask_mod, "get_app_state", lambda: fake_state)

    # Prior history -> bypass read AND write
    req_mt = ask_mod.AskReq(question="Còn gì nữa?", kb="daotao", session_id="sid-with-history")
    resp_mt = ask_mod.api_ask(req_mt, MagicMock())
    assert resp_mt["session_id"] == "sid-with-history"
    assert lock_used["acquired"] is True
    fake_cache.get.assert_not_called()
    fake_cache.put.assert_not_called()

    # No prior history -> uses cache_scope and strips session_id in cached payload
    fake_conv.get_session.return_value = types.SimpleNamespace(messages=[])
    lock_used["acquired"] = False
    req_st = ask_mod.AskReq(question="Điều 1 quy định gì?", kb="daotao", session_id="sid-fresh")
    ask_mod.api_ask(req_st, MagicMock())
    assert lock_used["acquired"] is True
    assert fake_cache.get.call_args.kwargs["cache_scope"] == fake_cache.put.call_args.kwargs["cache_scope"]
    assert "session_id" not in fake_cache.put.call_args.kwargs["response"]


def test_models_change_reranker_failure_returns_500_without_persisting(
    auth_client_with_routers, monkeypatch
):
    from routes import models as models_route
    from routes.state import get_app_state

    with tempfile.TemporaryDirectory() as tmp:
        reranker_dir = Path(tmp) / "reranker"
        reranker_dir.mkdir()
        fake = reranker_dir / "broken.bin"
        fake.write_bytes(b"bad")

        monkeypatch.setattr(models_route, "RERANKER_MODELS_DIR", reranker_dir)
        state = get_app_state()
        mock_cfg = MagicMock()
        monkeypatch.setattr(state, "_app_config", mock_cfg)

        # Case 1: loader raises on raise_on_error=True
        def _boom(path, raise_on_error=False):
            assert raise_on_error is True
            raise RuntimeError("corrupt model")

        monkeypatch.setattr(state, "_reranker_loader", _boom)
        r = auth_client_with_routers.post(
            "/models/change",
            json={"model_type": "reranker", "model_path": str(fake)},
        )
        assert r.status_code == 500
        mock_cfg.set_setting.assert_not_called()

        # Case 2: 1-arg stub returning None -> TypeError fallback -> None rejected
        monkeypatch.setattr(state, "_reranker_loader", lambda path: None)
        r2 = auth_client_with_routers.post(
            "/models/change",
            json={"model_type": "reranker", "model_path": str(fake)},
        )
        assert r2.status_code == 500
        mock_cfg.set_setting.assert_not_called()


def test_index_and_run_docx_tables_preload_and_safe_port(monkeypatch, tmp_path):
    sys.modules.setdefault("faiss", MagicMock())
    import index_and_run as entry

    # 1. Real DOCX table extraction (4 tables in QuyCheDaoTaoDaiHoc_HVHQ.docx)
    docs = entry.load_docs_for_kb("daotao")
    docx_texts = "\n".join(d["text"] for d in docs if d["path"].endswith(".docx"))
    assert "ĐHP" in docx_texts
    assert "ĐTĐ" in docx_texts
    assert "ĐTX" in docx_texts
    assert "ĐTH" in docx_texts
    assert "điểm trung bình học tập" in docx_texts
    assert "điểm trung bình tốt nghiệp" in docx_texts

    # Corrupt DOCX logs warning instead of silently passing
    corrupt_dir = tmp_path / "corruptkb"
    corrupt_dir.mkdir()
    (corrupt_dir / "bad.docx").write_bytes(b"not-a-zip")
    monkeypatch.setattr(entry, "DATA_DIR", tmp_path)
    warnings = []
    monkeypatch.setattr(entry.rag_logger, "warning", lambda tag, msg: warnings.append((tag, msg)))
    assert entry.load_docs_for_kb("corruptkb") == []
    assert any(tag == "LOAD_DOCS" for tag, _ in warnings)

    # 2. preload_models skips duplicate "Hello" LLM completion and skips reranker when disabled
    fake_llm_file = tmp_path / "m.gguf"
    fake_llm_file.write_bytes(b"GGUF")
    fake_llm = MagicMock()
    fake_emb = MagicMock()
    reranker_calls = []

    monkeypatch.setattr(entry, "_current_llm_path", str(fake_llm_file))
    monkeypatch.setattr(entry, "load_emb", lambda: fake_emb)
    monkeypatch.setattr(entry, "load_llm", lambda: fake_llm)
    monkeypatch.setattr(entry, "load_reranker", lambda: reranker_calls.append(True))
    monkeypatch.delenv("PRELOAD_RERANKER", raising=False)
    monkeypatch.setattr(
        entry,
        "app_config",
        types.SimpleNamespace(
            get_ui_settings=lambda: types.SimpleNamespace(use_reranker=False)
        ),
    )

    entry.preload_models()
    fake_llm.create_chat_completion.assert_not_called()
    assert reranker_calls == []

    # 3. _ensure_port_available fails cleanly without killing the bound socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        busy_port = srv.getsockname()[1]
        with pytest.raises(SystemExit, match="--port"):
            entry._ensure_port_available("127.0.0.1", busy_port)
        # Socket is still alive
        assert srv.getsockname()[1] == busy_port
