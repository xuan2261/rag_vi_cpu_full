from __future__ import annotations

import types


class _Logger:
    def start_timer(self, *args, **kwargs): pass
    def end_timer(self, *args, **kwargs): return 0.1
    def retrieval_performance(self, *args, **kwargs): pass
    def info(self, *args, **kwargs): pass


def _make_state(items_by_call):
    calls = []

    def hybrid_search(q, index, bm25, chunks, emb, *, top_k, pool, session_id, alpha=None, **kwargs):
        calls.append({"top_k": top_k, "pool": pool, "alpha": alpha, **kwargs})
        return items_by_call[min(len(calls) - 1, len(items_by_call) - 1)]

    state = types.SimpleNamespace()
    state.rag_logger = _Logger()
    state.normalize_text = lambda value: value
    state.hybrid_pool = 10
    state.get_index = lambda kb: ("index", ["chunk"], "bm25")
    state.hybrid_search = hybrid_search
    state.filter_context_by_query_intent = lambda q, items: (items, [])
    state.format_context = lambda items, **kwargs: (
        "|".join(i.get("text", "") for i in items),
        list(items),
    )
    state.current_llm_path = ""
    state.reorder_context = lambda items: items
    state.rerank_passages = lambda q, items, **kwargs: items
    state._calls = calls
    return state


def _make_req(question="Điều kiện thi lại học phần là gì?"):
    return types.SimpleNamespace(
        question=question,
        kb="daotao",
        top_k=3,
        multi_hop=False,
        use_reranker=False,
        llm_model=None,
    )


def test_low_confidence_retrieval_triggers_one_retry(monkeypatch):
    from core.config_values import get_config
    from routes import ask_pipeline

    config = get_config()
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_ENABLED", True, raising=False)
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_MIN_SCORE", 0.2, raising=False)
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_POOL_MULTIPLIER", 2.0, raising=False)
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_TOP_K_MULTIPLIER", 2.0, raising=False)

    low = [{"text": "weak", "score": 0.01, "low_confidence": True, "meta": {"source": "a"}}]
    better = [{"text": "better", "score": 0.8, "meta": {"source": "a"}}]
    state = _make_state([low, better])

    result = ask_pipeline._do_retrieval(_make_req(), state, None, None, "dbg")

    assert len(state._calls) == 2
    assert result[4][0]["text"] == "better"
    assert result[-1]["retrieval_retry"]["attempted"] is True
    assert result[-1]["retrieval_retry"]["reason"] == "low_score"
    assert result[-1]["retrieval_retry"]["selected"] is True


def test_high_confidence_retrieval_does_not_retry(monkeypatch):
    from core.config_values import get_config
    from routes import ask_pipeline

    config = get_config()
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_ENABLED", True, raising=False)
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_MIN_SCORE", 0.2, raising=False)

    strong = [{"text": "strong", "score": 0.9, "meta": {"source": "a"}}]
    state = _make_state([strong])

    result = ask_pipeline._do_retrieval(_make_req(), state, None, None, "dbg")

    assert len(state._calls) == 1
    assert result[4][0]["text"] == "strong"
    assert result[-1]["retrieval_retry"]["attempted"] is False
    assert result[-1]["retrieval_retry"]["reason"] == "high_confidence"


def test_retry_metadata_records_profile_without_internal_errors(monkeypatch):
    from core.config_values import get_config
    from routes import ask_pipeline

    config = get_config()
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_ENABLED", True, raising=False)
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_MIN_SCORE", 0.2, raising=False)
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_POOL_MULTIPLIER", 2.0, raising=False)
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_TOP_K_MULTIPLIER", 2.0, raising=False)

    low = [{"text": "weak", "score": 0.01, "low_confidence": True, "meta": {"source": "a"}}]
    state = _make_state([low, low])

    result = ask_pipeline._do_retrieval(
        _make_req("So sánh tiêu chuẩn giảng viên chính và giảng viên cao cấp"),
        state,
        None,
        None,
        "dbg",
    )

    metadata = result[-1]["retrieval_retry"]
    assert metadata["attempted"] is True
    assert metadata["profile"] == "comparison"
    assert metadata["selected"] is False
    assert metadata["exhausted"] is True
    assert "error" not in metadata


def test_retry_failure_does_not_exhaust_usable_original_context(monkeypatch):
    from core.config_values import get_config
    from routes import ask_pipeline

    config = get_config()
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_ENABLED", True, raising=False)
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_MIN_SCORE", 0.2, raising=False)

    usable = [{"text": "usable", "score": 0.15, "meta": {"source": "a"}}]
    weak_retry = [{"text": "weak retry", "score": 0.16, "meta": {"source": "b"}}]
    state = _make_state([usable, weak_retry])

    result = ask_pipeline._do_retrieval(_make_req(), state, None, None, "dbg")

    assert result[4][0]["text"] == "usable"
    assert result[-1]["retrieval_retry"]["selected"] is False
    assert result[-1]["retrieval_retry"]["exhausted"] is False


def test_retry_disabled_keeps_single_retrieval_call(monkeypatch):
    from core.config_values import get_config
    from routes import ask_pipeline

    config = get_config()
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_ENABLED", False, raising=False)
    monkeypatch.setattr(config, "RETRIEVAL_RETRY_MIN_SCORE", 0.2, raising=False)

    low = [{"text": "weak", "score": 0.01, "low_confidence": True, "meta": {"source": "a"}}]
    state = _make_state([low])

    result = ask_pipeline._do_retrieval(_make_req(), state, None, None, "dbg")

    assert len(state._calls) == 1
    assert result[4][0]["text"] == "weak"
    assert result[-1]["retrieval_retry"]["attempted"] is False
    assert result[-1]["retrieval_retry"]["reason"] == "disabled"


def test_public_retry_metadata_hides_internal_scores():
    from routes.ask_pipeline import _public_retrieval_retry_metadata

    metadata = _public_retrieval_retry_metadata({
        "attempted": True,
        "reason": "low_score",
        "profile": "legal_exact",
        "selected": False,
        "exhausted": True,
        "original_score": 0.01,
        "retry_score": 0.02,
    })

    assert metadata == {
        "attempted": True,
        "reason": "low_score",
        "profile": "legal_exact",
        "selected": False,
        "exhausted": True,
    }
