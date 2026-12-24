from core.chunking import (
    apply_contextual_index_texts,
    build_contextual_index_text,
    get_chunk_rerank_text,
    get_chunk_search_text,
)


def test_contextual_index_text_uses_metadata_without_absolute_path():
    chunk = {
        "text": "Nội dung điều khoản.",
        "meta": {
            "source": r"C:\private\data\daotao\QuyCheDaoTaoDaiHoc_HVHQ.docx",
            "article_full": "Điều 9. Thi kết thúc học phần",
            "role": "hoc_vien",
            "rank": "khac",
            "sub_chunk": 2,
        },
    }

    index_text = build_contextual_index_text(chunk, kb="daotao")

    assert index_text.startswith("Ngữ cảnh:\n")
    assert "Nội dung:\nNội dung điều khoản." in index_text
    assert "KB: daotao" in index_text
    assert "Tài liệu: QuyCheDaoTaoDaiHoc_HVHQ.docx" in index_text
    assert "Điều: Điều 9. Thi kết thúc học phần" in index_text
    assert "Đối tượng: hoc_vien" in index_text
    assert "Phần: 2" in index_text
    assert "C:\\private" not in index_text


def test_get_chunk_search_text_prefers_index_text_and_falls_back_to_text():
    enriched = {"text": "raw text", "index_text": "enriched text", "meta": {}}
    legacy = {"text": "raw text", "meta": {}}

    assert get_chunk_search_text(enriched) == "enriched text"
    assert get_chunk_search_text(legacy) == "raw text"
    assert get_chunk_rerank_text(enriched) == "raw text"
    assert get_chunk_rerank_text(enriched, use_contextual=True) == "enriched text"


def test_build_path_helper_adds_index_text_only_when_enabled():
    chunks = [{"text": "raw body", "meta": {"source": "doc.docx", "article_full": "Điều 1"}}]

    disabled_texts = apply_contextual_index_texts(chunks, kb="daotao", enabled=False)

    assert disabled_texts == ["raw body"]
    assert "index_text" not in chunks[0]

    enabled_texts = apply_contextual_index_texts(chunks, kb="daotao", enabled=True)

    assert enabled_texts[0] == chunks[0]["index_text"]
    assert "Tài liệu: doc.docx" in enabled_texts[0]
    assert chunks[0]["text"] == "raw body"


def test_reranker_uses_raw_text_by_default_and_preserves_raw_text(monkeypatch):
    from core import pipeline_executor

    captured = {}

    class FakeReranker:
        def compute_score(self, pairs, normalize=True):
            captured["pairs"] = pairs
            captured["normalize"] = normalize
            return [0.9]

    class FakeCache:
        def batch_get(self, _query, _texts):
            return {}

        def batch_put(self, query, texts, scores):
            captured["cache_put"] = (query, texts, scores)

    config = pipeline_executor.get_config()
    monkeypatch.setattr(config, "RERANKER_BATCH_SIZE", 8)
    monkeypatch.setattr(config, "RERANKER_MIN_SCORE", 0.1)
    monkeypatch.setattr(config, "RERANKER_MIN_PASSAGES", 1)
    monkeypatch.setattr("core.model_initializer.load_reranker", lambda: FakeReranker())
    monkeypatch.setattr("core.cache.get_rerank_cache", lambda: FakeCache())

    passages = [
        {
            "text": "raw body",
            "index_text": "enriched body",
            "meta": {"source": "doc.docx"},
        }
    ]

    result = pipeline_executor.rerank_passages("query", passages, top_k=1)

    assert captured["pairs"] == [("query", "raw body")]
    assert captured["cache_put"] == ("query", ["raw body"], [0.9])
    assert result[0]["text"] == "raw body"
    assert result[0]["rerank_score"] == 0.9


def test_reranker_uses_index_text_when_contextual_reranking_enabled(monkeypatch):
    from core import pipeline_executor

    captured = {}

    class FakeReranker:
        def compute_score(self, pairs, normalize=True):
            captured["pairs"] = pairs
            return [0.9]

    class FakeCache:
        def batch_get(self, _query, _texts):
            return {}

        def batch_put(self, query, texts, scores):
            captured["cache_put"] = (query, texts, scores)

    config = pipeline_executor.get_config()
    monkeypatch.setattr(config, "RERANKER_BATCH_SIZE", 8)
    monkeypatch.setattr(config, "RERANKER_MIN_SCORE", 0.1)
    monkeypatch.setattr(config, "RERANKER_MIN_PASSAGES", 1)
    monkeypatch.setattr(config, "CONTEXTUAL_RERANKING_ENABLED", True)
    monkeypatch.setattr("core.model_initializer.load_reranker", lambda: FakeReranker())
    monkeypatch.setattr("core.cache.get_rerank_cache", lambda: FakeCache())

    passages = [
        {
            "text": "raw body",
            "index_text": "enriched body",
            "meta": {"source": "doc.docx"},
        }
    ]

    pipeline_executor.rerank_passages("query", passages, top_k=1)

    assert captured["pairs"] == [("query", "enriched body")]
    assert captured["cache_put"] == ("query", ["enriched body"], [0.9])
