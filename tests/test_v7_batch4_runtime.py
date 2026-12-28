"""Focused tests for v7 Batch 4 runtime wiring, profile resolution, cache guards, and routes."""

from __future__ import annotations

import json
import os
import threading
import types
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]


class _SpyLock:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.events: list[str] = []

    def __enter__(self):
        self.events.append("enter")
        self._lock.acquire()
        return self

    def __exit__(self, *args):
        self.events.append("exit")
        self._lock.release()


class TestProfileResolutionAndConfig:
    def test_resolve_model_profile_target_priority(self, monkeypatch):
        import core.config_helpers as ch
        import core.model_initializer as mi

        for k in ("LLM_MODEL_PROFILE", "LLM_MODEL_NAME", "GGUF_PATH"):
            monkeypatch.delenv(k, raising=False)
        monkeypatch.setattr(mi, "_active_llm_model_hint", "")

        # Non-URL path takes precedence over env/hints.
        monkeypatch.setenv("LLM_MODEL_PROFILE", "vi-qwen2-rag")
        assert ch.resolve_model_profile_target("/models/arcee-vylinh.gguf") == "/models/arcee-vylinh.gguf"

        # URL resolves through LLM_MODEL_PROFILE first.
        assert ch.resolve_model_profile_target("http://127.0.0.1:8081") == "vi-qwen2-rag"

        # Then LLM_MODEL_NAME.
        monkeypatch.delenv("LLM_MODEL_PROFILE", raising=False)
        monkeypatch.setenv("LLM_MODEL_NAME", "qwen3-4b-instruct")
        assert ch.resolve_model_profile_target("http://127.0.0.1:8081") == "qwen3-4b-instruct"

        # Then _active_llm_model_hint.
        monkeypatch.delenv("LLM_MODEL_NAME", raising=False)
        monkeypatch.setattr(mi, "_active_llm_model_hint", "qwen3-hint")
        assert ch.resolve_model_profile_target("http://127.0.0.1:8081") == "qwen3-hint"

        # Then GGUF_PATH.
        monkeypatch.setattr(mi, "_active_llm_model_hint", "")
        monkeypatch.setenv("GGUF_PATH", "/models/qwen3-env.gguf")
        assert ch.resolve_model_profile_target("http://127.0.0.1:8081") == "/models/qwen3-env.gguf"

    def test_config_contextual_default_and_meta_keys(self, monkeypatch, tmp_path):
        from core.config_values import RAGConfig

        monkeypatch.delenv("CONTEXTUAL_INDEXING_ENABLED", raising=False)
        monkeypatch.setenv("LLM_MODEL_PROFILE", "qwen3-4b-instruct")

        RAGConfig.reset()
        try:
            cfg = RAGConfig(root_path=tmp_path)
            assert cfg.CONTEXTUAL_INDEXING_ENABLED is True

            params = cfg.get_generation_params("http://127.0.0.1:8081")
            assert params["_profile_name"] == "qwen3"
            assert params["_strip_thinking"] is True
            assert "max_context_tokens" not in params
            assert "max_passages" not in params
            assert "system_prompt_file" not in params
            assert "strip_thinking" not in params

            budget = cfg.get_context_budget_for_model("http://127.0.0.1:8081")
            assert budget == {"max_context_tokens": 1400, "max_passages": 4}

            custom_prompt = tmp_path / "system_prompt_qwen3.txt"
            custom_prompt.write_text("QWEN3_SYS", encoding="utf-8")
            assert cfg.get_system_prompt_for_model("http://127.0.0.1:8081") == "QWEN3_SYS"
        finally:
            RAGConfig.reset()

    def test_is_vi_qwen_rag_model_resolves_server_url(self, monkeypatch):
        from routes.ask_prompt_builder import is_vi_qwen_rag_model

        monkeypatch.setenv("LLM_MODEL_PROFILE", "vi-qwen2-rag-7b")
        state = SimpleNamespace(current_llm_path="http://127.0.0.1:8081")
        req = SimpleNamespace(llm_model=None)
        assert is_vi_qwen_rag_model(state, req) is True


class TestCallLlmLocked:
    def test_call_llm_locked_acquires_lock_across_secondary_callers(self, monkeypatch):
        import core.crag_evaluation as crag
        import core.kb_sample_generator as kbsg
        import core.model_initializer as mi
        import core.rrf_fusion as rrf
        import core.validation.retry_orchestrator as ro

        spy = _SpyLock()
        monkeypatch.setattr(mi, "_llm_inference_lock", spy)

        class FakeLLM:
            def __init__(self, content: str):
                self.content = content

            def create_chat_completion(self, **kwargs):
                assert spy.events[-1] == "enter"
                return {"choices": [{"message": {"content": self.content}}]}

        # 1. crag_evaluation (all 3 helpers)
        assert crag.grade_relevance_single(FakeLLM('{"score": 0.9}'), "q", {"text": "d"}) == 0.9
        assert crag.grade_relevance_batch(FakeLLM('[{"doc_id": 1, "score": 0.8}]'), "q", [{"text": "d"}]) == [0.8]
        assert crag.rewrite_query(FakeLLM('{"rewrites": ["q2"]}'), "q") == ["q2"]
        assert spy.events == ["enter", "exit"] * 3

        # 2. rrf_fusion
        variants = rrf.generate_query_variants_llm("q1", FakeLLM('["q2", "q3"]'), n=2)
        assert variants == ["q1", "q2", "q3"]
        assert spy.events == ["enter", "exit"] * 4

        # 3. kb_sample_generator
        out = kbsg._call_llm(FakeLLM("1. Hoi?"), "prompt")
        assert out == "1. Hoi?"
        assert spy.events == ["enter", "exit"] * 5

        # 4. retry_orchestrator
        fake_validation = SimpleNamespace(
            is_valid=False,
            is_grounded=False,
            groundedness_score=0.1,
            issues=["Echo response"],
            hallucination_risk="high",
        )
        fake_validator = SimpleNamespace(
            validate=lambda *a, **k: fake_validation,
            _is_not_found_response=lambda *a, **k: False,
            validate_article_references=lambda *a, **k: {"valid": True, "hallucinated": []},
        )
        monkeypatch.setattr(ro, "get_response_validator", lambda: fake_validator)
        ans, fb = ro.validate_response_with_feedback(
            ans="bad",
            context="Điều 1. Nội dung.",
            question="Hỏi?",
            ctx_items=[{"text": "Điều 1. Nội dung.", "meta": {"source": "a.docx", "article": "Điều 1"}, "rerank_score": 0.95}],
            llm=FakeLLM("Trả lời dài hơn câu hỏi rất nhiều kèm trích dẫn [1]."),
            config=SimpleNamespace(MAX_TOKENS=256, TOP_P=0.9),
            clean_response_text=lambda s: s,
            nice_title=lambda s: s,
        )
        assert fb["attempted"] is True
        assert spy.events == ["enter", "exit"] * 6


class TestLlamaServerHintAndValidation:
    def test_load_llama_server_client_rejects_ssrf_and_probes_models(self, monkeypatch):
        import core.model_initializer as mi

        monkeypatch.delenv("LLM_MODEL_PROFILE", raising=False)
        monkeypatch.delenv("LLM_MODEL_NAME", raising=False)
        monkeypatch.setattr(mi, "_llm_cache", None)
        monkeypatch.setattr(mi, "_current_llm_path", "")
        monkeypatch.setattr(mi, "_active_llm_model_hint", "")

        with pytest.raises(ValueError):
            mi._load_llama_server_client("http://169.254.169.254/latest/meta-data/")

        class FakeHttpClient:
            def get(self, path, timeout=0.5):
                assert path == "/v1/models"
                return SimpleNamespace(status_code=200, json=lambda: {"data": [{"id": "qwen3-8b.gguf"}]})

        class FakeServerClient:
            def __init__(self, base_url):
                self.base_url = base_url
                self._client = FakeHttpClient()

            def close(self):
                pass

        monkeypatch.setattr(mi, "LlamaServerClient", FakeServerClient)
        client = mi._load_llama_server_client("http://127.0.0.1:8081/")
        assert client.base_url == "http://127.0.0.1:8081"
        assert mi.get_active_llm_model_hint() == "qwen3-8b.gguf"
        assert mi.get_cached_llm() is client


class TestRAGCacheMixedDimensions:
    def test_mixed_384_to_768_dim_swap_never_raises(self):
        from core.cache import RAGCache

        cache = RAGCache(max_entries=10, ttl_seconds=60, semantic_threshold=0.8)
        e384 = np.ones(384, dtype=np.float32)
        e384 /= np.linalg.norm(e384)
        e768 = np.ones(768, dtype=np.float32)
        e768 /= np.linalg.norm(e768)

        cache.put("cau hoi 1", {"answer": "a1"}, kb="kb1", kb_version="v1", query_embedding=e384)
        # get() with mismatched 768-dim embedding returns miss instead of ValueError
        val, status = cache.get("cau hoi khac", kb="kb1", kb_version="v1", query_embedding=e768)
        assert val is None
        assert status == "miss"

        # put() with mismatched 768-dim embedding resets stale semantic vectors cleanly
        cache.put("cau hoi 2", {"answer": "a2"}, kb="kb1", kb_version="v1", query_embedding=e768)
        assert cache._semantic_embeddings is not None
        assert cache._semantic_embeddings.shape == (1, 768)
        val2, status2 = cache.get("cho hoi cau hoi 2", kb="kb1", kb_version="v1", query_embedding=e768)
        assert val2 == {"answer": "a2"}
        assert status2 == "semantic"


class TestAppStateKbVersionAndReranker:
    def test_get_kb_version_detects_nested_bm25s_and_legacy_files(self, tmp_path):
        from routes.state import AppState

        AppState.reset()
        try:
            state = AppState()
            state.set_config("INDEX_DIR", tmp_path)

            # Nested KB layout with .bm25s/*
            bm25s_dir = tmp_path / "kb_a" / "bm25.bm25s"
            bm25s_dir.mkdir(parents=True)
            data_file = bm25s_dir / "data.csc.index.npy"
            data_file.write_bytes(b"v1")
            os.utime(data_file, (1700000000, 1700000000))
            v1 = state.get_kb_version("kb_a")
            assert v1 != "unknown"

            os.utime(data_file, (1700000100, 1700000100))
            v2 = state.get_kb_version("kb_a")
            assert v2 != "unknown"
            assert v2 != v1

            # Legacy flat layout under INDEX_DIR
            legacy_bm25s = tmp_path / "bm25_kb_leg.bm25s"
            legacy_bm25s.mkdir()
            legacy_file = legacy_bm25s / "params.index.json"
            legacy_file.write_text("{}", encoding="utf-8")
            os.utime(legacy_file, (1700000000, 1700000000))
            lv1 = state.get_kb_version("kb_leg")
            assert lv1 != "unknown"

            os.utime(legacy_file, (1700000200, 1700000200))
            lv2 = state.get_kb_version("kb_leg")
            assert lv2 != lv1

            # Reranker path setter/property
            state.set_current_reranker_path("/models/reranker/bge-onnx")
            assert state.current_reranker_path == "/models/reranker/bge-onnx"
        finally:
            AppState.reset()


class TestModelsRoutes:
    def test_validate_model_path_rejects_url_scheme(self, tmp_path):
        from fastapi import HTTPException
        from routes.models import _validate_model_path

        with pytest.raises(HTTPException) as exc:
            _validate_model_path("http://127.0.0.1:8081", tmp_path, "LLM")
        assert exc.value.status_code == 400
        assert "URL schemes are not allowed" in exc.value.detail

    def test_get_models_discovers_pure_onnx_dirs_and_rerankers(self, monkeypatch, tmp_path):
        import routes.models as models_route
        from routes.state import AppState

        llm_dir = tmp_path / "model"
        emb_dir = tmp_path / "embedding"
        rr_dir = tmp_path / "reranker"
        llm_dir.mkdir()
        emb_onnx = emb_dir / "vi-emb-onnx"
        emb_onnx.mkdir(parents=True)
        (emb_onnx / "model.onnx").write_bytes(b"onnx-emb")
        rr_onnx = rr_dir / "bge-rr-onnx"
        rr_onnx.mkdir(parents=True)
        (rr_onnx / "model.onnx").write_bytes(b"onnx-rr")

        fake_onnx = types.ModuleType("core.onnx_embedding")
        fake_onnx.has_onnx_model = lambda p: (Path(p) / "model.onnx").exists()
        monkeypatch.setitem(os.sys.modules, "core.onnx_embedding", fake_onnx)

        monkeypatch.setattr(models_route, "LLM_MODELS_DIR", llm_dir)
        monkeypatch.setattr(models_route, "EMBEDDING_MODELS_DIR", emb_dir)
        monkeypatch.setattr(models_route, "RERANKER_MODELS_DIR", rr_dir)

        AppState.reset()
        try:
            state = AppState()
            state.set_current_emb_path(str(emb_onnx))
            state.set_current_reranker_path(str(rr_onnx))
            app = FastAPI()
            app.include_router(models_route.router)
            resp = TestClient(app).get("/models")
            assert resp.status_code == 200
            body = resp.json()
            assert [m["name"] for m in body["embedding_models"]] == ["vi-emb-onnx"]
            assert body["embedding_models"][0]["active"] is True
            assert [m["name"] for m in body["reranker_models"]] == ["bge-rr-onnx"]
            assert body["reranker_models"][0]["active"] is True
            assert str(tmp_path) not in json.dumps(body)
        finally:
            AppState.reset()

    def test_post_models_change_updates_state_invalidates_cache_and_blocks_ssrf(self, monkeypatch, tmp_path):
        import core.cache as cache_mod
        import routes.models as models_route
        from core.auth import require_admin
        from routes.state import AppState

        llm_dir = tmp_path / "model"
        emb_dir = tmp_path / "embedding"
        rr_dir = tmp_path / "reranker"
        for d in (llm_dir, emb_dir, rr_dir):
            d.mkdir()
        gguf = llm_dir / "qwen3.gguf"
        gguf.write_bytes(b"g")
        emb_model = emb_dir / "emb1"
        emb_model.mkdir()
        rr_model = rr_dir / "rr1"
        rr_model.mkdir()

        monkeypatch.setattr(models_route, "LLM_MODELS_DIR", llm_dir)
        monkeypatch.setattr(models_route, "EMBEDDING_MODELS_DIR", emb_dir)
        monkeypatch.setattr(models_route, "RERANKER_MODELS_DIR", rr_dir)
        monkeypatch.setattr("routes.state.rebuild_kb_routing_components", lambda *a, **k: None)

        fake_cache = MagicMock()
        monkeypatch.setattr(cache_mod, "get_cache", lambda: fake_cache)

        AppState.reset()
        try:
            state = AppState()
            loaded_llm: list[str] = []
            state.set_llm_loader(lambda p: loaded_llm.append(p))
            state.set_emb_loader(lambda p: object())
            state.set_reranker_loader(lambda p, raise_on_error=True: object())

            app = FastAPI()
            app.dependency_overrides[require_admin] = lambda: None
            app.include_router(models_route.router)
            client = TestClient(app)

            # SSRF blocked
            bad = client.post("/models/change", json={"model_type": "llm", "model_path": "http://169.254.169.254/latest/meta-data/"})
            assert bad.status_code == 400

            # Valid loopback llama-server URL succeeds without Path.exists()
            ok_srv = client.post("/models/change", json={"model_type": "llm", "model_path": "http://127.0.0.1:8081/"})
            assert ok_srv.status_code == 200
            assert state.current_llm_path == "http://127.0.0.1:8081"
            assert loaded_llm[-1] == "http://127.0.0.1:8081"

            # Local LLM updates state
            ok_llm = client.post("/models/change", json={"model_type": "llm", "model_path": str(gguf)})
            assert ok_llm.status_code == 200
            assert state.current_llm_path == str(gguf.resolve())

            # Embedding swap updates state and invalidates cache
            ok_emb = client.post("/models/change", json={"model_type": "embedding", "model_path": str(emb_model)})
            assert ok_emb.status_code == 200
            assert state.current_emb_path == str(emb_model.resolve())
            fake_cache.invalidate_all.assert_called_once()

            # Reranker swap updates state
            ok_rr = client.post("/models/change", json={"model_type": "reranker", "model_path": str(rr_model)})
            assert ok_rr.status_code == 200
            assert state.current_reranker_path == str(rr_model.resolve())
        finally:
            AppState.reset()


class TestHealthAndStatusLlamaServerUrls:
    def test_api_v1_and_system_status_handle_llama_server_url(self, monkeypatch, tmp_path):
        import core.model_initializer as mi
        import routes.api_v1 as api_v1
        import routes.system as sys_route
        from core.auth import require_admin

        emb_dir = tmp_path / "emb"
        emb_dir.mkdir()
        fake_state = SimpleNamespace(
            current_llm_path="http://127.0.0.1:8081",
            current_emb_path=str(emb_dir),
            kb_manager=None,
            app_config=None,
        )
        monkeypatch.setattr(api_v1, "get_state", lambda: fake_state)
        monkeypatch.setattr(sys_route, "get_app_state", lambda: fake_state)

        app = FastAPI()
        app.dependency_overrides[require_admin] = lambda: None
        app.include_router(api_v1.router)
        app.include_router(sys_route.router)
        client = TestClient(app)

        # Unhealthy server client -> ready=503, llm_exists=False
        monkeypatch.setattr(mi, "_llm_cache", SimpleNamespace(health_check=lambda: False))
        assert client.get("/api/v1/health/ready").status_code == 503
        assert client.get("/system/status").json()["status"]["models"]["llm_exists"] is False

        # Healthy server client -> ready=200, llm_exists=True
        monkeypatch.setattr(mi, "_llm_cache", SimpleNamespace(health_check=lambda: True))
        assert client.get("/api/v1/health/ready").status_code == 200
        h = client.get("/api/v1/health").json()["data"]
        assert h["components"]["llm"]["status"] == "healthy"
        assert client.get("/system/status").json()["status"]["models"]["llm_exists"] is True

        # Non-existent local path -> ready=503
        fake_state.current_llm_path = str(tmp_path / "missing.gguf")
        assert client.get("/api/v1/health/ready").status_code == 503


def test_start_v7_zero_torch_ps1_exports_profile_and_ort_threads():
    text = (REPO_ROOT / "scripts" / "start_v7_zero_torch.ps1").read_text(encoding="utf-8")
    assert "$env:LLM_MODEL_PROFILE = [System.IO.Path]::GetFileNameWithoutExtension($GgufModel)" in text
    assert "$env:ORT_NUM_THREADS = [Math]::Max(1, [Math]::Min(4, [Math]::Floor($Threads / 2)))" in text
