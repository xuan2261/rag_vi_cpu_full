"""Regressions found while auditing v7.1 (see docs/AUDIT_V7.2.md)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


@pytest.fixture(scope="module")
def chucdanh_chunks():
    from core.chunking import legal_chunk_article_based
    from core.doc_loader import load_documents

    doc = load_documents(DATA / "chucdanh")[0]
    return legal_chunk_article_based(doc["text"], doc["path"])


def _numbers(ids, chunks):
    return [chunks[i]["meta"]["article_number"] for i in ids]


# --- documents ---------------------------------------------------------------

def test_docx_keeps_equations_and_marks_image_formulas():
    from core.doc_loader import read_docx

    warnings = []
    text = read_docx(DATA / "daotao" / "QuyCheDaoTaoDaiHoc_HVHQ.docx", warnings.append)
    assert "B=(∑[i=1..N] b_i × n_i) / (∑[i=1..N] n_i)" in text
    assert "[Công thức dạng ảnh, xem văn bản gốc]" in text
    assert warnings and "công thức dạng ảnh" in warnings[0]


# --- structure-aware retrieval -------------------------------------------------

@pytest.mark.parametrize("query,article", [
    ("Bác sĩ cần bằng gì?", "94"),
    ("Bác sĩ chính cần bằng gì?", "95"),
    ("bac si cao cap can bang gi", "96"),
    ("Giáo viên trường quân sự quân khu cần gì?", "28"),
])
def test_title_score_separates_sibling_articles(chucdanh_chunks, query, article):
    from core.structural_search import title_scores

    scores = title_scores(query, chucdanh_chunks)
    assert chucdanh_chunks[max(scores, key=scores.get)]["meta"]["article_number"] == article


def test_article_reference_and_clause_are_pinned(chucdanh_chunks):
    from core.structural_search import pinned_ids

    assert set(_numbers(pinned_ids("Điều 45 quy định gì?", chucdanh_chunks), chucdanh_chunks)) == {"45"}
    first = pinned_ids("Khoản 2 Điều 11 yêu cầu gì?", chucdanh_chunks)[0]
    assert "\n2. Điều kiện cần có" in chucdanh_chunks[first]["text"]
    assert pinned_ids("Điều 999 quy định gì?", chucdanh_chunks) == []


def test_definition_question_finds_defining_line(chucdanh_chunks):
    from core.structural_search import pinned_ids

    for question in ("Tác giả chính là ai?", "Thế nào là tạp chí khoa học trong nước có uy tín?"):
        assert set(_numbers(pinned_ids(question, chucdanh_chunks), chucdanh_chunks)) == {"3"}


def test_rank_word_is_not_confused_with_ordinary_words():
    from utils.legal_utils import detect_role_and_rank_from_query, rank_from_title

    assert rank_from_title("Dược sĩ chính") == "chinh"
    assert rank_from_title("Phóng viên cao cấp") == "cao_cap"
    for phrase in ("học kì chính", "đào tạo chính quy", "Ban Tài chính", "Phòng Chính trị", "chương trình chính khóa"):
        assert rank_from_title(phrase) == "khac", phrase
    assert detect_role_and_rank_from_query("Phóng viên chính khác gì phóng viên cao cấp?") == (None, None)


def test_intent_filter_judges_the_title_not_the_body():
    from core.context import filter_context_by_query_intent

    item = {
        "text": "Điều 68. Biên tập viên chính\nCó trình độ lý luận chính trị cao cấp",
        "meta": {"article_title": "Biên tập viên chính", "article_full": "Điều 68. Biên tập viên chính"},
    }
    other = {"text": "Điều 69", "meta": {"article_title": "Biên tập viên cao cấp"}}
    kept, _ = filter_context_by_query_intent("Biên tập viên chính cần gì?", [item, other])
    assert kept == [item]


def test_bm25_reads_old_indexes_with_their_own_tokenizer(tmp_path):
    from core.bm25_index import BM25SIndex

    index = BM25SIndex.build(["học viên thi lại học phần", "bác sĩ quân y", "tàu biển"])
    index.save(tmp_path / "new.bm25s")
    assert BM25SIndex.load(tmp_path / "new.bm25s").tokenizer == "vi_bigram_v2"
    meta = tmp_path / "new.bm25s" / "meta.json"
    data = json.loads(meta.read_text(encoding="utf-8"))
    meta.write_text(json.dumps({**data, "tokenizer": "vi_dual_v1"}), encoding="utf-8")
    assert BM25SIndex.load(tmp_path / "new.bm25s").tokenizer == "vi_dual_v1"
    meta.write_text(json.dumps({**data, "tokenizer": "future"}), encoding="utf-8")
    with pytest.raises(ValueError, match="rebuild"):
        BM25SIndex.load(tmp_path / "new.bm25s")


# --- context for the LLM -------------------------------------------------------

def test_no_reranker_keeps_all_passages():
    from core.pipeline_executor import adaptive_passage_selection

    passages = [{"text": str(i), "rrf_score": 0.016 - i * 0.0002} for i in range(4)]
    assert len(adaptive_passage_selection(passages, max_k=5, min_passages=2)) == 4


def test_keyword_rule_cannot_remove_the_best_hit():
    from core.search import format_context_with_token_limit

    items = [
        {"meta": {"source": "a", "article": "Điều 49"}, "rrf_score": 0.03,
         "text": "Những học viên thi lần hai phải nộp lệ phí."},
        {"meta": {"source": "a", "article": "Điều 9"}, "rrf_score": 0.02,
         "text": "Sau khi học xong mỗi học phần học viên được dự thi hai lần."},
    ]
    context = format_context_with_token_limit(items, max_tokens=900, query="Thi lại có phải nộp tiền không?")
    assert "nộp lệ phí" in context


def test_long_first_passage_is_not_cut_to_an_equal_share():
    from core.search import format_context_with_token_limit

    long_text = "Điều 1\n" + "\n".join(f"dòng {i} nội dung" for i in range(120)) + "\nKẾT-THÚC"
    items = [{"meta": {"source": "a"}, "text": long_text}] + [
        {"meta": {"source": "a"}, "text": f"ngắn {i}"} for i in range(3)
    ]
    assert "KẾT-THÚC" in format_context_with_token_limit(items, max_tokens=1400)


def test_semantic_cache_never_mixes_up_ranks():
    from core.cache import RAGCache

    vec = np.array([1.0, 0.0], dtype=np.float32)  # the model sees them as identical
    cache = RAGCache(max_entries=5, semantic_threshold=0.8)
    cache.put("Giảng viên chính cần gì?", {"answer": "chính"}, "kb", "v", query_embedding=vec)
    assert cache.get("Giảng viên cao cấp cần gì?", "kb", "v", query_embedding=vec)[1] == "miss"
    assert cache.get("Cho hỏi giảng viên chính cần những gì ạ?", "kb", "v", query_embedding=vec)[1] == "semantic"


# --- runtime -------------------------------------------------------------------

def test_thinking_is_off_unless_enabled(monkeypatch):
    from core.llama_server_client import LlamaServerClient

    args = dict(temperature=0.1, max_tokens=8, top_p=0.9, repeat_penalty=1.0, stream=False, top_k=None, extra_kwargs={})
    client = LlamaServerClient("http://127.0.0.1:8081")
    assert client._build_payload([], **args)["chat_template_kwargs"] == {"enable_thinking": False}
    monkeypatch.setenv("LLM_ENABLE_THINKING", "1")
    assert client._build_payload([], **args)["chat_template_kwargs"] == {"enable_thinking": True}
    client.close()


def test_onnx_file_choice_skips_builds_for_other_cpus(tmp_path, monkeypatch):
    from core import onnx_model_files as files

    monkeypatch.setattr(files.platform, "machine", lambda: "AMD64")
    for name in ("model.onnx", "model_qint8_arm64_not_recommended.onnx", "model_fp32_not_recommended.onnx"):
        (tmp_path / name).write_bytes(b"x")
    assert files.resolve_onnx_model_file(tmp_path).name == "model.onnx"
    (tmp_path / "model_quantized.onnx").write_bytes(b"x")
    assert files.resolve_onnx_model_file(tmp_path).name == "model_quantized.onnx"


def test_embedding_uses_projected_output_and_prefixes(tmp_path, monkeypatch):
    from core import onnx_embedding as mod

    (tmp_path / "model.onnx").write_bytes(b"x")
    (tmp_path / "tokenizer.json").write_text("{}")
    (tmp_path / "config_sentence_transformers.json").write_text(
        json.dumps({"prompts": {"query": "task: search result | query: ", "document": "title: none | text: "}})
    )
    seen = []

    class Tok:
        def encode_batch(self, texts):
            seen.extend(texts)
            return [SimpleNamespace(ids=[1], attention_mask=[1], type_ids=[0]) for _ in texts]

    class Session:
        def get_inputs(self):
            return [SimpleNamespace(name="input_ids")]

        def get_outputs(self):
            return [SimpleNamespace(name="last_hidden_state"), SimpleNamespace(name="sentence_embedding")]

        def run(self, names, feeds):
            assert names == ["sentence_embedding"]
            return [np.array([[3.0, 4.0]] * len(feeds["input_ids"]), dtype=np.float32)]

    monkeypatch.setattr(mod, "_load_tokenizer", lambda *a: Tok())
    monkeypatch.setattr(mod, "_create_ort_session", lambda *a, **k: Session())
    emb = mod.OnnxInt8Embedding(tmp_path)
    assert np.allclose(emb.encode("câu hỏi"), [0.6, 0.8])
    emb.encode_documents(["đoạn văn"])
    assert seen == ["task: search result | query: câu hỏi", "title: none | text: đoạn văn"]


def test_refusal_metric_is_not_reported_without_an_answer():
    from core.rag_eval import score_case, summarize_results

    case = {"id": "n", "kb": "k", "answerable": False, "expected_sources": [], "expected_articles": []}
    junk = [{"text": "không liên quan", "meta": {"source": "x", "article": "Điều 1"}}]
    result = {"case": case, "metrics": score_case(case, junk), "error": ""}
    assert summarize_results([result])["not_found_pass"] is None
    wrong = {"case": case, "metrics": score_case(case, junk, answer="Lương là 10 triệu."), "error": ""}
    assert summarize_results([wrong])["not_found_pass"] == 0.0


def test_downloader_picks_one_loadable_build():
    from scripts.download_models import pick_files

    files = ["README.md", "tokenizer.json", "config.json", "onnx/model.onnx", "onnx/model.onnx_data",
             "onnx/model_fp16.onnx", "onnx/model_quantized.onnx", "onnx/model_quantized.onnx_data"]
    assert pick_files("embedding", files) == [
        "onnx/model_quantized.onnx", "onnx/model_quantized.onnx_data", "config.json", "tokenizer.json"]
    with pytest.raises(RuntimeError, match="tokenizer.json"):
        pick_files("embedding", ["model.onnx", "vocab.txt"])


# --- quality floor -------------------------------------------------------------

def test_answer_reaches_the_llm_context():
    """Fresh process: other tests replace faiss with a mock for the whole session."""
    code = (
        "import json, logging; logging.disable(logging.CRITICAL)\n"
        "from scripts.eval_context import CATALOGS, evaluate\n"
        "out = {}\n"
        "for name, path in CATALOGS.items():\n"
        "    cases = [c for c in json.loads(path.read_text(encoding='utf-8')) if c['answerable']]\n"
        "    out[name] = evaluate(cases, None, None, 'Qwen3.5-2B')['answer']\n"
        "print('RESULT ' + json.dumps(out))\n"
    )
    env = {**os.environ, "DATA_DIR": str(DATA), "RAG_DEBUG_PERSIST": "0", "PYTHONIOENCODING": "utf-8"}
    run = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
    line = next((ln for ln in run.stdout.splitlines() if ln.startswith("RESULT ")), None)
    assert line, run.stderr[-2000:]
    scores = json.loads(line[7:])
    assert scores["holdout"] >= 0.80, scores
    assert scores["golden"] >= 0.85, scores
