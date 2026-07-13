from __future__ import annotations

import subprocess
import types
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from fastapi import HTTPException


def test_equal_length_oversized_admin_tokens_do_not_match(monkeypatch):
    from core.auth import require_admin

    expected = "P" * 256 + "SECRET"
    forged = "P" * 256 + "XXXXXX"
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", expected)

    with pytest.raises(HTTPException) as exc:
        require_admin(f"Bearer {forged}")

    assert exc.value.status_code == 403


def test_application_startup_rejects_oversized_admin_token(monkeypatch):
    from core.app_factory import create_app

    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "A" * 257)
    with pytest.raises(RuntimeError, match="must be <= 256"):
        create_app(test_mode=True)


def test_precompute_transition_fails_when_go_live_cannot_be_persisted():
    from routes.knowledge_base import precompute_then_flip

    manager = Mock()
    manager.set_go_live.return_value = False
    state = types.SimpleNamespace(
        get_emb=lambda: Mock(),
        kb_manager=manager,
        current_emb_path="embedding-model",
    )

    with (
        patch("routes.state.get_app_state", return_value=state),
        patch("core.kb_descriptor.precompute_for_kb", return_value=True),
        patch(
            "core.kb_descriptor.DescriptorBuilder.compute_embedding_model_hash",
            return_value="hash",
        ),
        pytest.raises(RuntimeError, match="persist"),
    ):
        precompute_then_flip("kb_test")


def test_conversation_responses_bypass_shared_cache_and_session_id_is_not_cached():
    from routes.ask import AskReq, _cacheable_response, _should_use_response_cache

    conversational = AskReq(question="Còn điều kiện thứ hai?", session_id="alice")
    stateless = AskReq(question="Điều kiện tuyển sinh là gì?")

    assert _should_use_response_cache(conversational) is False
    assert _should_use_response_cache(stateless) is True
    custom_model = AskReq.model_construct(
        question="Điều kiện tuyển sinh là gì?",
        kb="default",
        top_k=5,
        use_hybrid=True,
        use_reranker=True,
        multi_hop=False,
        llm_model="custom.gguf",
        emb_model=None,
        force_vietnamese=False,
        include_debug=False,
        session_id=None,
    )
    assert _should_use_response_cache(custom_model) is False
    debug_request = AskReq(
        question="Điều kiện tuyển sinh là gì?",
        include_debug=True,
    )
    assert _should_use_response_cache(debug_request) is False
    assert _should_use_response_cache(stateless, auto_routed=True) is False
    assert "session_id" not in _cacheable_response(
        {"answer": "private", "session_id": "alice"}
    )


def test_context_formatter_returns_exact_included_items_with_contiguous_labels():
    from core.search import format_context_with_token_limit

    items = [
        {
            "text": "A" * 700,
            "meta": {"source": "first.pdf", "article": "Điều 1"},
        },
        {
            "text": "B" * 700,
            "meta": {"source": "second.pdf", "article": "Điều 2"},
        },
        {
            "text": "C" * 700,
            "meta": {"source": "third.pdf", "article": "Điều 3"},
        },
    ]

    context, included = format_context_with_token_limit(
        items,
        max_tokens=260,
        return_items=True,
    )

    assert included == items[:1]
    assert context.startswith("[1]")
    assert "[2]" not in context


def test_explicit_top_k_and_semantic_only_mode_reach_live_retrieval(monkeypatch):
    from routes import ask_pipeline
    from routes.ask import AskReq

    captured = {}

    class Logger:
        def start_timer(self, *args, **kwargs):
            return None

        def end_timer(self, *args, **kwargs):
            return 0.1

        def retrieval_performance(self, *args, **kwargs):
            return None

        def info(self, *args, **kwargs):
            return None

    def hybrid_search(*args, **kwargs):
        captured.update(kwargs)
        return [
            {
                "text": f"passage {index}",
                "score": 1 - index / 100,
                "meta": {"source": f"{index}.pdf", "article": f"Điều {index}"},
            }
            for index in range(9)
        ]

    def format_context(items, return_items=False, **kwargs):
        context = "\n".join(f"[{i}] {item['text']}" for i, item in enumerate(items, 1))
        return (context, list(items)) if return_items else context

    state = types.SimpleNamespace(
        rag_logger=Logger(),
        normalize_text=lambda value: value,
        hybrid_pool=50,
        get_index=lambda kb: (object(), [], object()),
        hybrid_search=hybrid_search,
        filter_context_by_query_intent=lambda query, items: (items, []),
        format_context=format_context,
        current_llm_path="",
    )
    req = AskReq(
        question="Học phí bao nhiêu?",
        top_k=9,
        use_hybrid=False,
        use_reranker=False,
    )

    _, _, _, _, ctx_items, _, _, _, config = ask_pipeline._do_retrieval(
        req,
        state,
        emb_model=object(),
        llm=None,
        debug_session_id="debug",
    )

    assert req.top_k == 9
    assert len(ctx_items) == 9
    assert captured["alpha"] == 1.0
    assert captured["bm25_boost"] == 0.0
    assert config["effective_hybrid"] is False


def test_multi_hop_honors_semantic_only_and_disabled_reranker():
    from core.search import multi_hop_context

    search_calls = []
    reranker = Mock()

    def search(*args, **kwargs):
        search_calls.append(kwargs)
        return [
            {
                "text": "passage",
                "meta": {"source": "source.pdf", "order": 1},
            }
        ]

    results = multi_hop_context(
        q="Câu hỏi phức tạp",
        kb="default",
        emb_model=object(),
        llm=object(),
        load_index_fn=lambda kb: (object(), [], object()),
        decompose_query_fn=lambda llm, query: ["ý thứ nhất"],
        hybrid_search_fn=search,
        rerank_passages_fn=reranker,
        use_hybrid=False,
        use_reranker=False,
    )

    assert results
    assert search_calls[0]["alpha"] == 1.0
    assert search_calls[0]["bm25_boost"] == 0.0
    reranker.assert_not_called()


def test_streaming_canonical_response_is_sanitized_sse():
    source = Path("routes/ask.py").read_text(encoding="utf-8")
    canonical_branch = source[source.index("if canon:", source.index("async def")) :]
    canonical_branch = canonical_branch[: canonical_branch.index("# Load LLM")]

    assert "canon = sanitize_answer(canon)" in canonical_branch
    assert 'media_type="text/event-stream"' in canonical_branch


def test_sse_parser_handles_fragmentation_utf8_and_nested_errors():
    script = r"""
const { createSSEParser } = require("./static/sse_parser.js");
const events = [];
const parser = createSSEParser((event) => events.push(event));
const bytes = new TextEncoder().encode(
  'data: {"type":"content","data":{"content":"Đúng"}}\n\n' +
  'data: {"type":"error","data":{"error":"failed"}}\n\n'
);
for (const byte of bytes) parser.push(Uint8Array.of(byte));
parser.finish();
if (events.length !== 2) throw new Error(`events=${events.length}`);
if (events[0].data.content !== "Đúng") throw new Error("utf8 content lost");
if (events[1].type !== "error" || events[1].data.error !== "failed") {
  throw new Error("nested error lost");
}
"""
    result = subprocess.run(
        ["node", "-e", script],
        cwd=Path.cwd(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_frontend_treats_complete_answer_as_authoritative():
    html = Path("static/index.html").read_text(encoding="utf-8")
    complete_start = html.index('if (data.type === "complete" && data.data)')
    complete_block = html[complete_start : complete_start + 900]

    assert "fullAnswer = finalAnswer;" in complete_block
    assert "shouldReplaceStreamingAnswer" not in complete_block
