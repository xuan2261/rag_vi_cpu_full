"""Tests for v7 Batch 2: LlamaServerClient, backend routing, and zero-torch manifest."""

from __future__ import annotations

import ast
import json
import sys
import types
from pathlib import Path

import httpx
import pytest

import core.llama_server_client as lsc
import core.model_initializer as mi
from core.config_values import get_config

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_sync_transport(captured: dict, body: dict | None = None, status: int = 200):
    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["json"] = json.loads(request.content.decode("utf-8")) if request.content else None
        payload = body if body is not None else {
            "id": "chatcmpl-1",
            "choices": [{"message": {"role": "assistant", "content": "Xin chào"}}],
        }
        return httpx.Response(status, json=payload)

    return httpx.MockTransport(handler)


def test_llama_server_client_sync_completion_and_payload():
    captured: dict = {}
    transport = _make_sync_transport(captured)
    with lsc.LlamaServerClient(
        "http://127.0.0.1:8081/",
        model_name="qwen2.5",
        api_key="secret",
        transport=transport,
    ) as client:
        assert client.base_url == "http://127.0.0.1:8081"
        out = client.create_chat_completion(
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.2,
            max_tokens=256,
            top_p=0.85,
            repeat_penalty=1.15,
            top_k=20,
            stop=["</s>"],
            unknown_ignored="nope",
        )

    assert captured["method"] == "POST"
    assert captured["url"] == "http://127.0.0.1:8081/v1/chat/completions"
    assert captured["headers"]["authorization"] == "Bearer secret"
    assert captured["json"] == {
        "model": "qwen2.5",
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "user", "content": "hi"}],
        "temperature": 0.2,
        "max_tokens": 256,
        "top_p": 0.85,
        "repeat_penalty": 1.15,
        "stream": False,
        "top_k": 20,
        "cache_prompt": True,
        "stop": ["</s>"],
    }
    assert out["choices"][0]["message"]["content"] == "Xin chào"
    assert out["usage"] == {}


def test_llama_server_client_sse_streaming():
    sse_body = "\n".join([
        "",
        ": keep-alive comment",
        'data: {"choices": [{"delta": {"content": "Xin "}}]}',
        "",
        'data:{"choices": [{"delta": {"content": "chào"}}]}',
        "data: [DONE]",
        'data: {"choices": [{"delta": {"content": "ignored"}}]}',
        "",
    ])
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            headers={"Content-Type": "text/event-stream"},
            content=sse_body.encode("utf-8"),
        )

    with lsc.LlamaServerClient("http://127.0.0.1:8081", transport=httpx.MockTransport(handler)) as client:
        gen = client.create_chat_completion(
            messages=[{"role": "user", "content": "hi"}],
            stream=True,
            top_k=10,
            repeat_penalty=1.1,
        )
        chunks = list(gen)

    assert captured["json"]["stream"] is True
    assert captured["json"]["top_k"] == 10
    assert captured["json"]["repeat_penalty"] == 1.1
    assert [c["choices"][0]["delta"]["content"] for c in chunks] == ["Xin ", "chào"]


@pytest.mark.parametrize("status,expected", [(200, True), (503, False)])
def test_llama_server_health_check(status: int, expected: bool):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        return httpx.Response(status)

    with lsc.LlamaServerClient("http://127.0.0.1:8081", transport=httpx.MockTransport(handler)) as client:
        assert client.health_check() is expected


def test_llama_server_health_check_handles_http_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with lsc.LlamaServerClient("http://127.0.0.1:8081", transport=httpx.MockTransport(handler)) as client:
        assert client.health_check() is False


def test_build_llama_server_command_and_flags():
    cmd = lsc.build_llama_server_command(
        "/usr/bin/llama-server",
        "/models/qwen.gguf",
        host="0.0.0.0",
        port=9001,
        ctx_len=2048,
        n_batch=256,
        n_threads=6,
        kv_cache_type="q8_0",
        use_mlock=False,
        cache_ram_mib=128,
        n_gpu_layers=0,
    )
    assert cmd[:4] == ["/usr/bin/llama-server", "-m", "/models/qwen.gguf", "--host"]
    assert "--no-chat-input-special" in cmd
    # Removed upstream: passing either makes llama-server exit at startup.
    assert "--no-mlock" not in cmd and "--mlock" not in cmd
    assert cmd[cmd.index("--parallel") + 1] == "1"
    assert cmd[cmd.index("-ctk") + 1] == "q8_0"
    assert cmd[cmd.index("-ctv") + 1] == "q8_0"
    assert cmd[cmd.index("--cache-ram") + 1] == "128"

    cmd_mlock = lsc.build_llama_server_command("llama-server", "m.gguf", use_mlock=True)
    assert cmd_mlock[cmd_mlock.index("--load-mode") + 1] == "mmap+mlock"


def test_is_server_url_and_normalize_bypass():
    assert lsc.is_server_url("http://127.0.0.1:8081") is True
    assert lsc.is_server_url("  https://llm.lan:8443/ ") is True
    assert lsc.is_server_url("/models/qwen.gguf") is False
    assert lsc.is_server_url("qwen.gguf") is False
    assert mi.normalize_llm_model_path("  http://127.0.0.1:8081/  ") == "http://127.0.0.1:8081/"


def test_llama_server_client_module_has_all_and_no_heavy_imports():
    assert lsc.__all__ == [
        "LlamaServerClient",
        "build_llama_server_command",
        "is_server_url",
        "validate_llama_server_url",
    ]
    tree = ast.parse((REPO_ROOT / "core" / "llama_server_client.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert "llama_cpp" not in imported
    assert "torch" not in imported


def test_load_llm_routes_to_llama_server_without_llama_cpp(monkeypatch):
    cfg = get_config()
    monkeypatch.setitem(sys.modules, "llama_cpp", None)
    monkeypatch.setattr(mi, "_llm_cache", None)
    monkeypatch.setattr(mi, "_current_llm_path", "")
    monkeypatch.setattr(cfg, "LLM_BACKEND", "llama_server")
    monkeypatch.setattr(cfg, "LLAMA_SERVER_URL", "http://127.0.0.1:8085")

    client = mi.load_llm()
    try:
        assert isinstance(client, lsc.LlamaServerClient)
        assert client.base_url == "http://127.0.0.1:8085"
        assert mi.get_current_llm_path() == "http://127.0.0.1:8085"
        assert mi.load_llm() is client
    finally:
        client.close()
        monkeypatch.setattr(mi, "_llm_cache", None)
        monkeypatch.setattr(mi, "_current_llm_path", "")

    # Auto mode routes when LLAMA_SERVER_URL is set.
    monkeypatch.setattr(cfg, "LLM_BACKEND", "auto")
    monkeypatch.setattr(cfg, "LLAMA_SERVER_URL", "http://127.0.0.1:8090/")
    client2 = mi.load_llm()
    try:
        assert isinstance(client2, lsc.LlamaServerClient)
        assert client2.base_url == "http://127.0.0.1:8090"
    finally:
        client2.close()
        monkeypatch.setattr(mi, "_llm_cache", None)
        monkeypatch.setattr(mi, "_current_llm_path", "")


def test_load_emb_routes_to_onnx_without_torch_or_st(monkeypatch, tmp_path: Path):
    onnx_dir = tmp_path / "emb-onnx"
    onnx_dir.mkdir()
    (onnx_dir / "model.onnx").write_bytes(b"fake")

    calls: list[dict] = []

    class FakeOnnxEmb:
        def __init__(self, model_path, num_threads=None, quant_preference="int8"):
            calls.append({
                "model_path": model_path,
                "num_threads": num_threads,
                "quant_preference": quant_preference,
            })

    fake_mod = types.ModuleType("core.onnx_embedding")
    fake_mod.OnnxInt8Embedding = FakeOnnxEmb
    fake_mod.has_onnx_model = lambda p: (Path(p) / "model.onnx").exists()

    cfg = get_config()
    monkeypatch.setitem(sys.modules, "core.onnx_embedding", fake_mod)
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    monkeypatch.setitem(sys.modules, "torch", None)
    monkeypatch.setattr(cfg, "EMBEDDING_BACKEND", "auto")
    monkeypatch.setattr(cfg, "ONNX_QUANT_PREFERENCE", "int8")
    monkeypatch.setattr(mi, "_emb_cache", None)
    monkeypatch.setattr(mi, "_current_emb_path", "")

    emb = mi.load_emb(str(onnx_dir))
    assert isinstance(emb, FakeOnnxEmb)
    assert len(calls) == 1
    assert calls[0]["model_path"] == str(onnx_dir.resolve())
    assert calls[0]["num_threads"] is None  # backend splits cores with llama-server
    assert calls[0]["quant_preference"] == "int8"

    # Explicit onnx backend errors clearly when no ONNX model exists.
    empty_dir = tmp_path / "emb-empty"
    empty_dir.mkdir()
    monkeypatch.setattr(cfg, "EMBEDDING_BACKEND", "onnx")
    with pytest.raises(RuntimeError, match="EMBEDDING_BACKEND=onnx"):
        mi.load_emb(str(empty_dir))


def test_load_reranker_routes_to_onnx_when_flag_reranker_is_none(monkeypatch, tmp_path: Path):
    onnx_dir = tmp_path / "reranker-onnx"
    onnx_dir.mkdir()
    (onnx_dir / "model.onnx").write_bytes(b"fake")

    calls: list[dict] = []

    class FakeOnnxReranker:
        def __init__(self, model_path, num_threads=None, quant_preference="int8"):
            calls.append({
                "model_path": model_path,
                "num_threads": num_threads,
                "quant_preference": quant_preference,
            })

    fake_emb_mod = types.ModuleType("core.onnx_embedding")
    fake_emb_mod.has_onnx_model = lambda p: (Path(p) / "model.onnx").exists()

    fake_rerank_mod = types.ModuleType("core.onnx_reranker")
    fake_rerank_mod.OnnxInt8Reranker = FakeOnnxReranker

    cfg = get_config()
    monkeypatch.setattr(mi, "FlagReranker", None)
    monkeypatch.setitem(sys.modules, "core.onnx_embedding", fake_emb_mod)
    monkeypatch.setitem(sys.modules, "core.onnx_reranker", fake_rerank_mod)
    monkeypatch.setattr(cfg, "RERANKER_BACKEND", "auto")
    monkeypatch.setattr(cfg, "ONNX_QUANT_PREFERENCE", "int8")
    monkeypatch.setattr(mi, "_reranker_cache", None)
    monkeypatch.setattr(mi, "_current_reranker_path", "")

    rr = mi.load_reranker(str(onnx_dir))
    assert isinstance(rr, FakeOnnxReranker)
    assert len(calls) == 1
    assert calls[0]["model_path"] == str(onnx_dir)
    assert calls[0]["num_threads"] is None  # backend splits cores with llama-server
    assert calls[0]["quant_preference"] == "int8"

    # Error restores previous cached reranker and re-raises when raise_on_error=True.
    class FailingReranker:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("boom")

    fake_rerank_mod.OnnxInt8Reranker = FailingReranker
    monkeypatch.setattr(cfg, "RERANKER_BACKEND", "onnx")
    with pytest.raises(RuntimeError, match="boom"):
        mi.load_reranker(str(tmp_path / "bad-reranker"), raise_on_error=True)
    assert mi._reranker_cache is rr
    assert mi._current_reranker_path == str(onnx_dir)


def test_requirements_zero_torch_manifest():
    manifest = REPO_ROOT / "requirements-zero-torch.txt"
    assert manifest.exists()
    text = manifest.read_text(encoding="utf-8")
    assert "\x00" not in text
    lower = text.lower()
    for required in ("onnxruntime", "tokenizers", "bm25s", "httpx"):
        assert required in lower, f"Missing {required} in requirements-zero-torch.txt"
    for forbidden in ("torch", "flagembedding", "sentence-transformers", "llama-cpp-python"):
        assert forbidden not in lower, f"Forbidden {forbidden} found in requirements-zero-torch.txt"


def test_requirements_in_and_txt_include_v7_deps():
    for name in ("requirements.in", "requirements.txt"):
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        assert "\x00" not in text
        lower = text.lower()
        for required in ("onnxruntime", "tokenizers", "bm25s", "httpx"):
            assert required in lower, f"Missing {required} in {name}"
