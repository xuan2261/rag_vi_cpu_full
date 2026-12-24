"""Tests for v7 Batch 4 CPU/ONNX/cache optimizations and llama-server hardening."""

from __future__ import annotations

import json
import types
from pathlib import Path
from types import SimpleNamespace

import httpx
import numpy as np
import onnxruntime as ort
import pytest

from core import cache as cache_mod
from core import kb_resolver
from core import llama_server_client as lsc
from core import onnx_embedding as onnx_emb
from core import onnx_reranker as onnx_rr
from core.config_values import get_config
from routes import ask_routing


def _write_tokenizer(directory: Path, *, fixed_pad_len: int | None = None) -> Path:
    padding = None
    if fixed_pad_len is not None:
        padding = {
            "strategy": {"Fixed": fixed_pad_len},
            "direction": "Right",
            "pad_to_multiple_of": None,
            "pad_id": 0,
            "pad_type_id": 0,
            "pad_token": "[PAD]",
        }
    spec = {
        "version": "1.0",
        "truncation": None,
        "padding": padding,
        "added_tokens": [
            {"id": 0, "content": "[PAD]", "single_word": False, "lstrip": False, "rstrip": False, "normalized": False, "special": True},
            {"id": 1, "content": "[UNK]", "single_word": False, "lstrip": False, "rstrip": False, "normalized": False, "special": True},
            {"id": 2, "content": "[CLS]", "single_word": False, "lstrip": False, "rstrip": False, "normalized": False, "special": True},
            {"id": 3, "content": "[SEP]", "single_word": False, "lstrip": False, "rstrip": False, "normalized": False, "special": True},
        ],
        "normalizer": None,
        "pre_tokenizer": {"type": "Whitespace"},
        "post_processor": {
            "type": "TemplateProcessing",
            "single": [
                {"SpecialToken": {"id": "[CLS]", "type_id": 0}},
                {"Sequence": {"id": "A", "type_id": 0}},
                {"SpecialToken": {"id": "[SEP]", "type_id": 0}},
            ],
            "pair": [
                {"SpecialToken": {"id": "[CLS]", "type_id": 0}},
                {"Sequence": {"id": "A", "type_id": 0}},
                {"SpecialToken": {"id": "[SEP]", "type_id": 0}},
                {"Sequence": {"id": "B", "type_id": 1}},
                {"SpecialToken": {"id": "[SEP]", "type_id": 1}},
            ],
            "special_tokens": {
                "[CLS]": {"id": "[CLS]", "ids": [2], "tokens": ["[CLS]"]},
                "[SEP]": {"id": "[SEP]", "ids": [3], "tokens": ["[SEP]"]},
            },
        },
        "decoder": {"type": "WordPiece", "prefix": "##", "cleanup": True},
        "model": {
            "type": "WordPiece",
            "unk_token": "[UNK]",
            "continuing_subword_prefix": "##",
            "max_input_chars_per_word": 100,
            "vocab": {
                "[PAD]": 0,
                "[UNK]": 1,
                "[CLS]": 2,
                "[SEP]": 3,
                "xin": 4,
                "chao": 5,
                "viet": 6,
                "nam": 7,
                "hoc": 8,
                "vien": 9,
                "hai": 10,
                "quan": 11,
            },
        },
    }
    tok_path = directory / "tokenizer.json"
    tok_path.parent.mkdir(parents=True, exist_ok=True)
    tok_path.write_text(json.dumps(spec), encoding="utf-8")
    return tok_path


class _FakeSession:
    def __init__(self, input_names: list[str], runner):
        self._input_names = input_names
        self._runner = runner
        self.calls: list[dict[str, np.ndarray]] = []

    def get_inputs(self):
        return [SimpleNamespace(name=n) for n in self._input_names]

    def run(self, _outputs, feeds):
        self.calls.append({k: np.array(v, copy=True) for k, v in feeds.items()})
        return self._runner(feeds)


def _patch_ort(monkeypatch, input_names: list[str], runner):
    created: list[dict] = []

    def _factory(model_path, sess_options=None, providers=None):
        sess = _FakeSession(input_names, runner)
        created.append({"model_path": model_path, "sess_options": sess_options, "providers": providers, "session": sess})
        return sess

    monkeypatch.setattr(ort, "InferenceSession", _factory)
    return created


def _make_model_dir(tmp_path: Path, *, fixed_pad_len: int | None = None) -> Path:
    d = tmp_path / "onnx_model"
    d.mkdir(parents=True, exist_ok=True)
    (d / "model_quantized.onnx").write_bytes(b"fake")
    _write_tokenizer(d, fixed_pad_len=fixed_pad_len)
    return d


def test_load_tokenizer_strips_fixed_512_padding_to_dynamic(tmp_path: Path):
    tok_path = _write_tokenizer(tmp_path / "tok", fixed_pad_len=512)
    tok = onnx_emb._load_tokenizer(tok_path, max_length=256)
    encs = tok.encode_batch(["xin", "xin chao viet nam"])
    assert [len(e.ids) for e in encs] == [6, 6]
    assert encs[0].ids[-1] == 0
    assert encs[0].attention_mask == [1, 1, 1, 0, 0, 0]


def test_create_ort_session_tuning_and_thread_resolution(tmp_path: Path, monkeypatch):
    onnx_file = tmp_path / "m.onnx"
    onnx_file.write_bytes(b"fake")
    created = _patch_ort(monkeypatch, ["input_ids"], lambda feeds: [np.zeros((1, 2), dtype=np.float32)])
    cfg = get_config()

    monkeypatch.delenv("ORT_NUM_THREADS", raising=False)
    monkeypatch.delenv("LLM_BACKEND", raising=False)
    monkeypatch.delenv("LLAMA_SERVER_URL", raising=False)
    monkeypatch.setenv("ORT_DISABLE_MEM_ARENA", "1")
    monkeypatch.setattr(cfg, "N_THREADS", 8, raising=False)
    monkeypatch.setattr(cfg, "LLM_BACKEND", "llama_server", raising=False)
    monkeypatch.setattr(cfg, "LLAMA_SERVER_URL", "", raising=False)

    onnx_emb._create_ort_session(onnx_file)
    opts = created[-1]["sess_options"]
    assert opts.execution_mode == ort.ExecutionMode.ORT_SEQUENTIAL
    assert opts.get_session_config_entry("session.intra_op.allow_spinning") == "0"
    assert opts.enable_cpu_mem_arena is False
    assert opts.intra_op_num_threads == 4  # min(4, 8 // 2)

    # ORT_NUM_THREADS env var overrides half-core heuristic.
    monkeypatch.setenv("ORT_NUM_THREADS", "3")
    monkeypatch.delenv("ORT_DISABLE_MEM_ARENA", raising=False)
    onnx_emb._create_ort_session(onnx_file)
    opts2 = created[-1]["sess_options"]
    assert opts2.intra_op_num_threads == 3
    assert opts2.enable_cpu_mem_arena is True

    # Non-llama_server uses full N_THREADS when ORT_NUM_THREADS unset.
    monkeypatch.delenv("ORT_NUM_THREADS", raising=False)
    monkeypatch.setattr(cfg, "LLM_BACKEND", "in_process", raising=False)
    monkeypatch.setattr(cfg, "N_THREADS", 6, raising=False)
    assert onnx_emb._resolve_num_threads() == 6

    # Env LLAMA_SERVER_URL triggers half-core cap even if cfg says in_process.
    monkeypatch.setenv("LLAMA_SERVER_URL", "http://127.0.0.1:8081")
    assert onnx_emb._resolve_num_threads() == 3


def test_reranker_length_sorted_micro_batch_size_4_preserves_order(tmp_path: Path, monkeypatch):
    import inspect

    assert inspect.signature(onnx_rr.OnnxInt8Reranker.compute_score).parameters["batch_size"].default == 4
    d = _make_model_dir(tmp_path, fixed_pad_len=512)

    def _runner(feeds):
        # Deterministic score from active token count so order mismatch is immediately caught.
        active = np.sum(feeds["attention_mask"], axis=1).astype(np.float32)
        return [active.reshape(-1, 1)]

    created = _patch_ort(monkeypatch, ["input_ids", "attention_mask"], _runner)
    rr = onnx_rr.OnnxInt8Reranker(d, num_threads=2)

    long_doc = " ".join(["hoc vien hai quan viet nam"] * 5)
    pairs = [
        ("xin", long_doc),
        ("xin", "chao"),
        ("viet", long_doc),
        ("hoc", "vien"),
        ("hai", long_doc),
        ("nam", "xin"),
        ("chao", long_doc),
        ("viet", "nam"),
    ]
    scores = rr.compute_score(pairs, normalize=False)
    calls = created[0]["session"].calls
    assert [c["input_ids"].shape[0] for c in calls] == [4, 4]
    short_seq_len = calls[0]["input_ids"].shape[1]
    long_seq_len = calls[1]["input_ids"].shape[1]
    assert short_seq_len < long_seq_len

    expected = [float(sum(rr._tokenizer.encode((q, d_txt)).attention_mask)) for q, d_txt in pairs]
    assert scores == expected


def test_embedding_length_sorted_batching_restores_original_order(tmp_path: Path, monkeypatch):
    d = _make_model_dir(tmp_path, fixed_pad_len=512)

    def _runner(feeds):
        mask = feeds["attention_mask"].astype(np.float32)
        ids = feeds["input_ids"].astype(np.float32)
        active = np.sum(mask, axis=1, keepdims=True)
        tok1 = ids[:, 1:2]
        return [np.concatenate([active, tok1], axis=1)]

    created = _patch_ort(monkeypatch, ["input_ids", "attention_mask"], _runner)
    emb = onnx_emb.OnnxInt8Embedding(d, num_threads=2)

    long_txt = " ".join(["hoc vien hai quan viet nam"] * 4)
    texts = [long_txt, "xin", "chao viet nam", "nam", long_txt + " xin", "hoc"]
    vecs = emb.encode(texts, batch_size=2, normalize_embeddings=False)
    assert vecs.shape == (6, 2)

    calls = created[0]["session"].calls
    assert [c["input_ids"].shape[0] for c in calls] == [2, 2, 2]
    assert calls[0]["input_ids"].shape[1] < calls[2]["input_ids"].shape[1]

    for i, txt in enumerate(texts):
        enc = emb._tokenizer.encode(txt)
        assert np.allclose(vecs[i], [float(sum(enc.attention_mask)), float(enc.ids[1])])


def test_llama_server_client_cache_prompt_timeout_limits_and_ssrf_guard(monkeypatch):
    captured: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    assert "validate_llama_server_url" in lsc.__all__
    monkeypatch.delenv("LLAMA_SERVER_ALLOWED_HOSTS", raising=False)
    assert lsc.validate_llama_server_url("http://127.0.0.1:8081/") == "http://127.0.0.1:8081"
    assert lsc.validate_llama_server_url("https://localhost:8443") == "https://localhost:8443"
    assert lsc.validate_llama_server_url("http://[::1]:8081/") == "http://[::1]:8081"

    for bad_url in (
        "http://169.254.169.254/latest/meta-data",
        "http://evil.example.com:8081",
        "file:///etc/passwd",
        "not-a-url",
        "http:///nohost",
    ):
        with pytest.raises(ValueError):
            lsc.validate_llama_server_url(bad_url)
        with pytest.raises(ValueError):
            lsc.LlamaServerClient(bad_url)

    with lsc.LlamaServerClient(
        "http://127.0.0.1:8081/", timeout=90.0, transport=httpx.MockTransport(handler)
    ) as client:
        assert client._client.timeout == httpx.Timeout(connect=5.0, read=90.0, write=10.0, pool=5.0)
        client.create_chat_completion([{"role": "user", "content": "hi"}])
        client.create_chat_completion([{"role": "user", "content": "hi"}], cache_prompt=False)
        client.create_chat_completion([{"role": "user", "content": "hi"}], cache_prompt=None)

    assert captured[0]["cache_prompt"] is True
    assert captured[1]["cache_prompt"] is False
    assert captured[2]["cache_prompt"] is True

    monkeypatch.setenv("LLAMA_SERVER_ALLOWED_HOSTS", "127.0.0.1,llm.lan")
    assert lsc.validate_llama_server_url("http://LLM.LAN:8080/") == "http://LLM.LAN:8080"


def test_kb_resolver_and_ask_routing_use_embedding_cache():
    cache_mod.reset_all_caches()
    calls = {"encode": 0, "get_emb": 0}

    class _SpyEmb:
        def encode(self, text, normalize_embeddings=True):
            calls["encode"] += 1
            return np.array([1.0, 0.0], dtype=np.float32)

    spy = _SpyEmb()

    def _get_emb():
        calls["get_emb"] += 1
        return spy

    from core.kb_router import CandidateScore, RoutingDecision, RoutingMode

    class _Router:
        def route(self, query, query_embedding=None):
            assert query_embedding is not None
            return RoutingDecision(
                kb_name="daotao",
                mode=RoutingMode.SILENT,
                confidence=0.9,
                top1_sim=0.9,
                margin=0.4,
                top3_candidates=[CandidateScore("daotao", 0.9)],
            )

    req = types.SimpleNamespace(kb="auto", question="Quy chế đào tạo", session_id=None)
    state = types.SimpleNamespace(
        kb_router=_Router(),
        chitchat_gate=None,
        session_kb_store=None,
        current_emb_path="emb-b4",
        normalize_text=lambda s: s.strip().lower(),
        get_emb=_get_emb,
    )

    out1 = ask_routing.maybe_resolve_auto_kb(req, state)
    assert out1.resolved_kb == "daotao"
    assert calls["encode"] == 1
    assert calls["get_emb"] == 1

    # Second auto-route hits EmbeddingCache directly without calling get_emb() or encode().
    out2 = ask_routing.maybe_resolve_auto_kb(req, state)
    assert out2.resolved_kb == "daotao"
    assert calls["encode"] == 1
    assert calls["get_emb"] == 1

    # Direct _encode_query with same emb_path also hits cache.
    vec = kb_resolver._encode_query(spy, "Quy chế đào tạo", emb_path="emb-b4")
    assert vec is not None and vec.shape == (2,)
    assert calls["encode"] == 1

    # When kb_router is absent, maybe_resolve_auto_kb does not call get_emb().
    state_no_router = types.SimpleNamespace(
        kb_router=None, current_emb_path="emb-b4", get_emb=_get_emb
    )
    out3 = ask_routing.maybe_resolve_auto_kb(req, state_no_router)
    assert out3.resolved_kb == "default"
    assert calls["get_emb"] == 1
