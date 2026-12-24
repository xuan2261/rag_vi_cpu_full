"""Tests for PyTorch-free ONNX embedding and reranker backends."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import onnxruntime as ort
import pytest

import core.onnx_embedding as onnx_emb
import core.onnx_reranker as onnx_rr


def _write_wordpiece_tokenizer(directory: Path) -> Path:
    spec = {
        "version": "1.0",
        "truncation": None,
        "padding": None,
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
    def __init__(self, input_names: list[str], runner, created_log: list[dict]):
        self._input_names = input_names
        self._runner = runner
        self.calls: list[dict[str, np.ndarray]] = []
        self._created_log = created_log

    def get_inputs(self):
        return [SimpleNamespace(name=n) for n in self._input_names]

    def run(self, _outputs, feeds):
        self.calls.append({k: np.array(v, copy=True) for k, v in feeds.items()})
        return self._runner(feeds)


def _patch_ort_session(monkeypatch, input_names: list[str], runner):
    created: list[dict] = []
    sessions: list[_FakeSession] = []

    def _factory(model_path, sess_options=None, providers=None):
        sess = _FakeSession(input_names, runner, created)
        sessions.append(sess)
        created.append({
            "model_path": model_path,
            "sess_options": sess_options,
            "providers": providers,
            "session": sess,
        })
        return sess

    monkeypatch.setattr(ort, "InferenceSession", _factory)
    return created


def _make_model_dir(tmp_path: Path, onnx_rel: str = "model_quantized.onnx", with_tok: bool = True) -> Path:
    model_dir = tmp_path / "model"
    onnx_path = model_dir / onnx_rel
    onnx_path.parent.mkdir(parents=True, exist_ok=True)
    onnx_path.write_bytes(b"fake-onnx")
    if with_tok:
        _write_wordpiece_tokenizer(model_dir)
    return model_dir


def test_resolve_onnx_model_file_priority_int8_vs_fp32_fp16(tmp_path: Path):
    d = tmp_path / "m"
    d.mkdir()
    names = [
        "aaa_other.onnx",
        "model.onnx",
        "model_fp16.onnx",
        "custom_quant.onnx",
        "int8_fast.onnx",
        "model_int8.onnx",
        "int8_accurate.onnx",
        "model_quantized.onnx",
    ]
    for name in names:
        (d / name).write_bytes(b"x")

    assert onnx_emb.resolve_onnx_model_file(d, "int8").name == "model_quantized.onnx"
    (d / "model_quantized.onnx").unlink()
    assert onnx_emb.resolve_onnx_model_file(d, "int8").name == "int8_accurate.onnx"
    (d / "int8_accurate.onnx").unlink()
    assert onnx_emb.resolve_onnx_model_file(d, "int8").name == "model_int8.onnx"
    (d / "model_int8.onnx").unlink()
    assert onnx_emb.resolve_onnx_model_file(d, "int8").name == "int8_fast.onnx"
    (d / "int8_fast.onnx").unlink()
    assert onnx_emb.resolve_onnx_model_file(d, "int8").name == "custom_quant.onnx"

    assert onnx_emb.resolve_onnx_model_file(d, "fp32").name == "model.onnx"
    assert onnx_emb.resolve_onnx_model_file(d, "fp16").name == "model_fp16.onnx"
    (d / "model.onnx").unlink()
    assert onnx_emb.resolve_onnx_model_file(d, "fp32").name == "model_fp16.onnx"
    (d / "model_fp16.onnx").unlink()
    assert onnx_emb.resolve_onnx_model_file(d, "int8").name == "custom_quant.onnx"
    (d / "custom_quant.onnx").unlink()
    assert onnx_emb.resolve_onnx_model_file(d, "int8").name == "aaa_other.onnx"


def test_resolve_onnx_subdir_and_direct_file(tmp_path: Path):
    d = _make_model_dir(tmp_path, onnx_rel="onnx/model_quantized.onnx", with_tok=False)
    (d / "model.onnx").write_bytes(b"fp32")
    assert onnx_emb.resolve_onnx_model_file(d, "int8") == d / "onnx" / "model_quantized.onnx"
    assert onnx_emb.resolve_onnx_model_file(d, "fp32") == d / "model.onnx"

    direct = d / "onnx" / "model_quantized.onnx"
    assert onnx_emb.resolve_onnx_model_file(direct) == direct
    not_onnx = d / "README.txt"
    not_onnx.write_text("hi", encoding="utf-8")
    assert onnx_emb.resolve_onnx_model_file(not_onnx) is None
    assert onnx_emb.resolve_onnx_model_file(tmp_path / "missing") is None


def test_has_onnx_model(tmp_path: Path):
    d_no_tok = _make_model_dir(tmp_path / "a", onnx_rel="onnx/model_quantized.onnx", with_tok=False)
    assert onnx_emb.has_onnx_model(d_no_tok) is False
    assert onnx_emb.has_onnx_model(tmp_path / "nonexistent") is False

    # tokenizer.json in parent of onnx/ dir (i.e. onnx_file.parent.parent)
    _write_wordpiece_tokenizer(d_no_tok)
    assert onnx_emb.has_onnx_model(d_no_tok / "onnx" / "model_quantized.onnx") is True
    assert onnx_emb.has_onnx_model(d_no_tok) is True


def test_embedding_missing_files_raise(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        onnx_emb.OnnxInt8Embedding(tmp_path / "nope")
    d = _make_model_dir(tmp_path, with_tok=False)
    with pytest.raises(FileNotFoundError):
        onnx_emb.OnnxInt8Embedding(d)


def test_embedding_shapes_norm_batching_and_input_filter(tmp_path: Path, monkeypatch):
    d = _make_model_dir(tmp_path)

    def _runner(feeds):
        ids = feeds["input_ids"]
        bsz, seq = ids.shape
        out = np.zeros((bsz, seq, 4), dtype=np.float32)
        for i in range(bsz):
            out[i, :, 0] = float(i + 1)
            out[i, :, 1] = float(ids[i, 1])
            out[i, :, 2] = 2.0
            out[i, :, 3] = 0.0
        return [out]

    created = _patch_ort_session(monkeypatch, ["input_ids", "attention_mask"], _runner)
    emb = onnx_emb.OnnxInt8Embedding(d, num_threads=2)

    assert created[0]["providers"] == ["CPUExecutionProvider"]
    opts = created[0]["sess_options"]
    assert opts.intra_op_num_threads == 2
    assert opts.inter_op_num_threads == 1
    assert opts.graph_optimization_level == ort.GraphOptimizationLevel.ORT_ENABLE_ALL

    single = emb.encode("xin chao")
    assert single.dtype == np.float32
    assert single.shape == (4,)
    assert np.isclose(np.linalg.norm(single), 1.0, atol=1e-6)

    empty = emb.encode([])
    assert empty.dtype == np.float32
    assert empty.shape == (0, 0)

    texts = ["xin chao", "viet nam", "hoc vien hai quan", "chao", "nam"]
    vecs = emb.encode(texts, batch_size=2, normalize_embeddings=True)
    assert vecs.dtype == np.float32
    assert vecs.shape == (5, 4)
    assert np.allclose(np.linalg.norm(vecs, axis=1), 1.0, atol=1e-6)

    calls = created[0]["session"].calls
    # 1 single call + 3 batched calls (2, 2, 1)
    assert [c["input_ids"].shape[0] for c in calls] == [1, 2, 2, 1]
    for call in calls:
        assert set(call.keys()) == {"input_ids", "attention_mask"}
        assert call["input_ids"].dtype == np.int64
        assert call["attention_mask"].dtype == np.int64


def test_embedding_masked_mean_vs_cls_pooling_and_2d_output(tmp_path: Path, monkeypatch):
    d = _make_model_dir(tmp_path)

    def _runner_3d(feeds):
        mask = feeds["attention_mask"]
        bsz, seq = mask.shape
        out = np.zeros((bsz, seq, 3), dtype=np.float32)
        out[:, 0, :] = [10.0, 0.0, 0.0]  # CLS token
        for i in range(bsz):
            for t in range(1, seq):
                # Corrupt padded positions with extreme values to verify masking.
                out[i, t, :] = [0.0, 4.0, 2.0] if mask[i, t] == 1 else [9999.0, -9999.0, 5000.0]
        return [out]

    _patch_ort_session(monkeypatch, ["input_ids", "attention_mask", "token_type_ids"], _runner_3d)
    emb_mean = onnx_emb.OnnxInt8Embedding(d)
    vec_mean = emb_mean.encode(["xin chao viet nam", "xin"], normalize_embeddings=False)
    # Row 0 has 6 active tokens: 1 CLS + 5 non-CLS -> (10/6, 20/6, 10/6)
    # Row 1 has 3 active tokens: 1 CLS + 2 non-CLS -> (10/3, 8/3, 4/3)
    assert np.allclose(vec_mean[0], [10.0 / 6.0, 20.0 / 6.0, 10.0 / 6.0], atol=1e-5)
    assert np.allclose(vec_mean[1], [10.0 / 3.0, 8.0 / 3.0, 4.0 / 3.0], atol=1e-5)

    pooling_dir = d / "1_Pooling"
    pooling_dir.mkdir()
    (pooling_dir / "config.json").write_text(
        json.dumps({"pooling_mode_cls_token": True, "pooling_mode_mean_tokens": False}),
        encoding="utf-8",
    )
    emb_cls = onnx_emb.OnnxInt8Embedding(d)
    vec_cls = emb_cls.encode("xin", normalize_embeddings=False)
    assert np.allclose(vec_cls, [10.0, 0.0, 0.0], atol=1e-5)

    # Pre-pooled 2D output passes through directly.
    _patch_ort_session(
        monkeypatch,
        ["input_ids", "attention_mask"],
        lambda feeds: [np.full((feeds["input_ids"].shape[0], 3), 3.0, dtype=np.float32)],
    )
    emb_2d = onnx_emb.OnnxInt8Embedding(d)
    vec_2d = emb_2d.encode(["xin", "chao"], normalize_embeddings=False)
    assert vec_2d.shape == (2, 3)
    assert np.allclose(vec_2d, 3.0)


def test_embedding_phobert_max_length_and_huge_cap(tmp_path: Path, monkeypatch):
    d_pho = _make_model_dir(tmp_path / "pho")
    (d_pho / "config.json").write_text(
        json.dumps({"model_type": "roberta", "max_position_embeddings": 258}),
        encoding="utf-8",
    )
    (d_pho / "tokenizer_config.json").write_text(
        json.dumps({"model_max_length": 1e30}),
        encoding="utf-8",
    )
    _patch_ort_session(
        monkeypatch,
        ["input_ids", "attention_mask"],
        lambda feeds: [np.ones((feeds["input_ids"].shape[0], 2), dtype=np.float32)],
    )
    assert onnx_emb.OnnxInt8Embedding(d_pho).max_length == 256

    d_huge = _make_model_dir(tmp_path / "huge")
    (d_huge / "tokenizer_config.json").write_text(
        json.dumps({"model_max_length": 1e30}),
        encoding="utf-8",
    )
    assert onnx_emb.OnnxInt8Embedding(d_huge).max_length == 512


def test_reranker_contracts_sigmoid_softmax_and_batching(tmp_path: Path, monkeypatch):
    d = _make_model_dir(tmp_path)

    # Shape (B, 1) logits
    def _runner_1(feeds):
        n = feeds["input_ids"].shape[0]
        raw = np.linspace(-2.0, 2.0, n, dtype=np.float32).reshape(n, 1)
        return [raw]

    created = _patch_ort_session(monkeypatch, ["input_ids", "attention_mask"], _runner_1)
    rr = onnx_rr.OnnxInt8Reranker(d, max_length=128, num_threads=3)
    assert created[0]["providers"] == ["CPUExecutionProvider"]
    assert created[0]["sess_options"].intra_op_num_threads == 3

    assert rr.compute_score([]) == []

    s_tuple = rr.compute_score(("xin", "chao"), normalize=True)
    assert isinstance(s_tuple, float)
    assert np.isclose(s_tuple, 1.0 / (1.0 + np.exp(2.0)), atol=1e-6)

    s_list_pair = rr.compute_score(["xin", "chao"], normalize=False)
    assert isinstance(s_list_pair, float)
    assert np.isclose(s_list_pair, -2.0, atol=1e-6)

    pairs = [("xin", "chao"), ("viet", "nam"), ("hoc", "vien"), ("hai", "quan"), ("xin", "nam")]
    raw_scores = rr.compute_score(pairs, normalize=False, batch_size=2)
    assert isinstance(raw_scores, list)
    assert len(raw_scores) == 5
    norm_scores = rr.compute_score(pairs, normalize=True, batch_size=2)
    assert all(0.0 < s < 1.0 for s in norm_scores)
    assert np.isclose(norm_scores[0], 1.0 / (1.0 + np.exp(-raw_scores[0])), atol=1e-6)

    # Single-element list of pairs returns list[float], not bare float.
    one = rr.compute_score([("xin", "chao")], normalize=False)
    assert isinstance(one, list) and len(one) == 1

    # Verify token_type_ids was filtered out and batch sizes were 2, 2, 1
    # (calls[-1] is the single-pair list call right above).
    batch_calls = created[0]["session"].calls[-4:-1]
    assert [c["input_ids"].shape[0] for c in batch_calls] == [2, 2, 1]
    assert all(set(c.keys()) == {"input_ids", "attention_mask"} for c in batch_calls)

    # Shape (B,) logits with extreme values (no overflow/NaN).
    _patch_ort_session(
        monkeypatch,
        ["input_ids", "attention_mask"],
        lambda _feeds: [np.array([-1000.0, 1000.0], dtype=np.float32)],
    )
    rr_1d = onnx_rr.OnnxInt8Reranker(d)
    ext = rr_1d.compute_score([("xin", "chao"), ("viet", "nam")], normalize=True)
    assert np.all(np.isfinite(ext)) and 0.0 <= ext[0] < 1e-6 and 1.0 - 1e-6 < ext[1] <= 1.0

    # Shape (B, 2) logits with softmax normalization
    _patch_ort_session(
        monkeypatch,
        ["input_ids", "attention_mask", "token_type_ids"],
        lambda _feeds: [np.array([[0.0, 2.0], [3.0, 1.0]], dtype=np.float32)],
    )
    rr2 = onnx_rr.OnnxInt8Reranker(d)
    sm = rr2.compute_score([("xin", "chao"), ("viet", "nam")], normalize=True)
    assert np.isclose(sm[0], np.exp(2.0) / (1.0 + np.exp(2.0)), atol=1e-6)
    assert np.isclose(sm[1], np.exp(1.0) / (np.exp(3.0) + np.exp(1.0)), atol=1e-6)
    raw2 = rr2.compute_score([("xin", "chao"), ("viet", "nam")], normalize=False)
    assert np.allclose(raw2, [2.0, 1.0], atol=1e-6)


def test_zero_pytorch_imports_in_fresh_subprocess():
    code = (
        "import sys; "
        "import core.onnx_embedding, core.onnx_reranker; "
        "forbidden = ('torch', 'transformers', 'sentence_transformers', 'FlagEmbedding'); "
        "found = [m for m in forbidden if m in sys.modules]; "
        "assert not found, f'Unexpected heavy imports: {found}'; "
        "assert core.onnx_embedding.__all__ == ['OnnxInt8Embedding', 'has_onnx_model', 'resolve_onnx_model_file']; "
        "assert core.onnx_reranker.__all__ == ['OnnxInt8Reranker']"
    )
    res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert res.returncode == 0, f"stderr={res.stderr}\nstdout={res.stdout}"
