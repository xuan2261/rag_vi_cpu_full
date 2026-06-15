from __future__ import annotations

import json


class _Cfg:
    MAX_TOKENS = 512
    TOP_P = 0.9


def _ctx_item(score=0.95):
    return {
        "text": "Điều 9. Thi kết thúc học phần. Học viên đủ điều kiện dự thi.",
        "meta": {"source": "doc.docx", "article": "Điều 9. Thi kết thúc học phần"},
        "rerank_score": score,
    }


def test_out_of_context_article_reference_triggers_fallback_feedback():
    from core.validation.retry_orchestrator import validate_response_with_feedback

    class BadRetryLLM:
        def create_chat_completion(self, **kwargs):
            return {"choices": [{"message": {"content": "**Tra loi:** Theo Điều 85 [1]."}}]}

    answer, feedback = validate_response_with_feedback(
        ans="**Tra loi:** Theo Điều 85, học viên được thi lại [1].",
        context="[1] Điều 9. Thi kết thúc học phần.",
        question="Điều kiện thi lại?",
        ctx_items=[_ctx_item()],
        llm=BadRetryLLM(),
        config=_Cfg(),
        clean_response_text=lambda text: text,
        nice_title=lambda source: source,
    )

    assert feedback["attempted"] is True
    assert "hallucinated_article" in feedback["reasons"]
    assert feedback["final_action"] == "fallback"
    assert "Điều 85" not in answer


def test_not_found_answer_exempt_from_missing_citation_feedback():
    from core.validation.retry_orchestrator import validate_response_with_feedback

    class UnusedLLM:
        def create_chat_completion(self, **kwargs):
            raise AssertionError("not-found answer should not retry")

    answer, feedback = validate_response_with_feedback(
        ans="Không tìm thấy thông tin này trong tài liệu hiện có.",
        context="[1] Điều 9. Thi kết thúc học phần.",
        question="Ngoài lề?",
        ctx_items=[_ctx_item()],
        llm=UnusedLLM(),
        config=_Cfg(),
        clean_response_text=lambda text: text,
        nice_title=lambda source: source,
    )

    assert answer.startswith("Không tìm thấy")
    assert feedback["attempted"] is False
    assert feedback["final_action"] == "keep"


def test_sync_and_stream_use_same_feedback_contract():
    from routes.ask import _public_validation_feedback as sync_public
    from routes.ask_streaming_handler import _public_validation_feedback as stream_public

    raw = {
        "attempted": True,
        "final_action": "fallback",
        "reasons": ["high_hallucination"],
        "grounded": False,
        "groundedness_score": 0.91,
        "issues": ["internal detail"],
    }

    assert sync_public(raw) == stream_public(raw)
    assert set(sync_public(raw)) == {"attempted", "final_action", "reasons", "grounded"}


def test_high_hallucination_triggers_bounded_fallback():
    from core.validation.retry_orchestrator import validate_response_with_feedback

    class BadRetryLLM:
        def create_chat_completion(self, **kwargs):
            return {"choices": [{"message": {"content": "Có thể là theo kinh nghiệm thường thì vậy [1]."}}]}

    answer, feedback = validate_response_with_feedback(
        ans="**Tra loi:** Có thể là theo kinh nghiệm thường thì điều này đúng [1].",
        context="Điều 9. Thi kết thúc học phần.",
        question="Điều kiện thi lại?",
        ctx_items=[_ctx_item()],
        llm=BadRetryLLM(),
        config=_Cfg(),
        clean_response_text=lambda text: text,
        nice_title=lambda source: source,
    )

    assert feedback["attempted"] is True
    assert "high_hallucination" in feedback["reasons"]
    assert feedback["final_action"] == "fallback"
    assert "Có thể là theo kinh nghiệm" not in answer


def test_missing_citations_with_strong_context_skips_llm_retry():
    from core.validation.retry_orchestrator import validate_response_with_feedback

    class UnusedLLM:
        calls = 0

        def create_chat_completion(self, **kwargs):
            self.calls += 1
            raise AssertionError("missing-citation fallback should not spend a retry")

    llm = UnusedLLM()
    answer, feedback = validate_response_with_feedback(
        ans="**Trả lời:** Học viên đủ điều kiện dự thi.",
        context="Điều 9. Thi kết thúc học phần. Học viên đủ điều kiện dự thi.",
        question="Học viên có đủ điều kiện dự thi không?",
        ctx_items=[_ctx_item(score=0.95)],
        llm=llm,
        config=_Cfg(),
        clean_response_text=lambda text: text,
        nice_title=lambda source: source,
    )

    assert llm.calls == 0
    assert feedback["attempted"] is True
    assert feedback["final_action"] == "fallback"
    assert "missing_citations" in feedback["reasons"]
    assert "Theo tài liệu" in answer


def test_echo_with_strong_context_still_uses_llm_retry():
    from core.validation.retry_orchestrator import validate_response_with_feedback

    class RetryLLM:
        calls = 0

        def create_chat_completion(self, **kwargs):
            self.calls += 1
            return {
                "choices": [{
                    "message": {
                        "content": (
                            "**Trả lời:** Học viên đủ điều kiện dự thi khi đáp ứng "
                            "quy định trong Điều 9 về thi kết thúc học phần [1]."
                        )
                    }
                }]
            }

    llm = RetryLLM()
    answer, feedback = validate_response_with_feedback(
        ans="**Trả lời:** Học viên có đủ điều kiện dự thi không? [1]",
        context="Điều 9. Thi kết thúc học phần. Học viên đủ điều kiện dự thi.",
        question="Học viên có đủ điều kiện dự thi không?",
        ctx_items=[_ctx_item(score=0.95)],
        llm=llm,
        config=_Cfg(),
        clean_response_text=lambda text: text,
        nice_title=lambda source: source,
    )

    assert llm.calls == 1
    assert feedback["attempted"] is True
    assert feedback["final_action"] == "retry"
    assert "echo" in feedback["reasons"]
    assert answer.endswith("[1].")


def test_sync_ask_sanitizes_after_validation_feedback():
    from routes.ask import api_ask
    import inspect

    source = inspect.getsource(api_ask)
    validate_pos = source.index("validate_response_with_feedback(")
    sanitize_pos = source.index("ans = sanitize_answer(ans)", validate_pos)
    assert sanitize_pos > validate_pos


def test_public_validation_feedback_hides_internal_scores():
    from routes.ask import _public_validation_feedback

    public = _public_validation_feedback({
        "attempted": True,
        "final_action": "fallback",
        "reasons": ["low_groundedness"],
        "grounded": False,
        "groundedness_score": 0.99,
        "article_hallucinated": ["Điều 85"],
        "issues": ["internal"],
    })

    assert public == {
        "attempted": True,
        "final_action": "fallback",
        "reasons": ["low_groundedness"],
        "grounded": False,
    }


def test_public_retrieval_retry_feedback_hides_internal_scores():
    from routes.ask_pipeline import _public_retrieval_retry_metadata

    public = _public_retrieval_retry_metadata({
        "attempted": True,
        "reason": "low_confidence",
        "profile": "semantic_broad",
        "selected": False,
        "exhausted": True,
        "initial_score": 0.12,
        "retry_score": 0.34,
        "paths": ["internal"],
    })

    assert public == {
        "attempted": True,
        "reason": "low_confidence",
        "profile": "semantic_broad",
        "selected": False,
        "exhausted": True,
    }


def test_streaming_keeps_realtime_chunks_and_marks_fallback_authoritative(monkeypatch):
    import routes.ask_streaming_handler as handler
    from routes.ask_streaming_handler import create_streaming_response_generator

    class Req:
        kb = "test"
        question = "Điều kiện thi lại?"
        llm_model = "test-model"
        emb_model = "test-emb"
        use_reranker = False
        use_hybrid = False
        multi_hop = False
        include_debug = False

    class Logger:
        def info(self, *args, **kwargs): pass
        def start_timer(self, *args, **kwargs): pass
        def end_timer(self, *args, **kwargs): return 1.0
        def debug(self, *args, **kwargs): pass
        def error(self, *args, **kwargs): pass
        def track_metric(self, *args, **kwargs): pass
        def llm_generation(self, *args, **kwargs): pass

    class Debugger:
        def breakpoint(self, *args, **kwargs): pass
        def end_session(self, *args, **kwargs): pass

    class Tracker:
        def end_session(self, *args, **kwargs): pass

    class State:
        rag_logger = Logger()
        rag_debugger = Debugger()
        model_tracker = Tracker()
        clean_response_text = staticmethod(lambda text, **kwargs: text)
        nice_title = staticmethod(lambda source: source)
        current_llm_path = "test-model"
        current_emb_path = "test-emb"

    class LLM:
        def create_chat_completion(self, **kwargs):
            if kwargs.get("stream"):
                def stream():
                    for part in ["Có thể là theo kinh nghiệm ", "thường thì vậy [1]."]:
                        yield {"choices": [{"delta": {"content": part}}]}
                return stream()
            return {"choices": [{"message": {"content": "Có thể là theo kinh nghiệm thường thì vậy [1]."}}]}

    monkeypatch.setattr(handler, "get_app_state", lambda: State())

    events = list(create_streaming_response_generator(
        Req(),
        {"max_tokens": 1000},
        "debug-id",
        None,
        LLM(),
        None,
        None,
        None,
        [_ctx_item()],
        "[1] Điều 9. Thi kết thúc học phần.",
        "sys",
        "prompt",
        "q",
        0.1,
        "emb-id",
        "llm-id",
        0.0,
    ))

    content_chunks = []
    complete = None
    for event in events:
        if not event.startswith("data: "):
            continue
        payload = json.loads(event[6:])
        if payload["type"] == "content":
            content_chunks.append(payload["data"]["content"])
        if payload["type"] == "complete":
            complete = payload["data"]

    streamed_text = "".join(content_chunks)
    assert "Có thể là theo kinh nghiệm" in streamed_text
    assert complete["validation"]["final_action"] == "fallback"
    assert complete["answer"] != streamed_text


def test_streaming_content_matches_final_sanitized_answer(monkeypatch):
    import routes.ask_streaming_handler as handler
    from routes.ask_streaming_handler import create_streaming_response_generator

    class Req:
        kb = "test"
        question = "Điều kiện thi lại?"
        llm_model = "test-model"
        emb_model = "test-emb"
        use_reranker = False
        use_hybrid = False
        multi_hop = False
        include_debug = False

    class Logger:
        def info(self, *args, **kwargs): pass
        def start_timer(self, *args, **kwargs): pass
        def end_timer(self, *args, **kwargs): return 1.0
        def debug(self, *args, **kwargs): pass
        def error(self, *args, **kwargs): pass
        def track_metric(self, *args, **kwargs): pass
        def llm_generation(self, *args, **kwargs): pass

    class Debugger:
        def breakpoint(self, *args, **kwargs): pass
        def end_session(self, *args, **kwargs): pass

    class Tracker:
        def end_session(self, *args, **kwargs): pass

    class State:
        rag_logger = Logger()
        rag_debugger = Debugger()
        model_tracker = Tracker()
        clean_response_text = staticmethod(lambda text, **kwargs: text)
        nice_title = staticmethod(lambda source: source)
        current_llm_path = "test-model"
        current_emb_path = "test-emb"

    class LLM:
        def create_chat_completion(self, **kwargs):
            content = "Theo Điều 9. Thi kết thúc học phần <script>alert(1)</script> [1]."
            if kwargs.get("stream"):
                return iter([{"choices": [{"delta": {"content": content}}]}])
            return {"choices": [{"message": {"content": content}}]}

    monkeypatch.setattr(handler, "get_app_state", lambda: State())

    events = list(create_streaming_response_generator(
        Req(),
        {"max_tokens": 1000},
        "debug-id",
        None,
        LLM(),
        None,
        None,
        None,
        [_ctx_item()],
        "[1] Điều 9. Thi kết thúc học phần.",
        "sys",
        "prompt",
        "q",
        0.1,
        "emb-id",
        "llm-id",
        0.0,
    ))

    content_chunks = []
    complete = None
    for event in events:
        if not event.startswith("data: "):
            continue
        payload = json.loads(event[6:])
        if payload["type"] == "content":
            content_chunks.append(payload["data"]["content"])
        if payload["type"] == "complete":
            complete = payload["data"]

    streamed_text = "".join(content_chunks)
    assert "<script>" not in streamed_text
    assert streamed_text == complete["answer"]


def test_sync_ask_passes_ctx_items_to_prompt_builder():
    from routes.ask import api_ask
    import inspect

    source = inspect.getsource(api_ask)
    assert "_build_prompts(req, state, context, q, ctx_items, classification)" in source


def test_cached_response_strips_debug_and_adds_validation():
    from routes.ask import _cacheable_response, _public_cached_response

    cached = _cacheable_response({
        "answer": "ok",
        "citations": [],
        "mode": "rag",
        "debug": {"session_id": "secret"},
        "retrieval_retry": {
            "attempted": True,
            "reason": "low_confidence",
            "initial_score": 0.1,
        },
    })

    assert "debug" not in cached
    assert cached["validation"] == {
        "attempted": False,
        "final_action": "keep",
        "reasons": [],
        "grounded": True,
    }
    assert cached["retrieval_retry"] == {
        "attempted": True,
        "reason": "low_confidence",
    }

    public = _public_cached_response(
        {**cached, "debug": {"session_id": "secret"}},
        include_debug=False,
    )
    assert "debug" not in public

    debug_public = _public_cached_response(
        {
            **cached,
            "debug": {
                "session_id": "secret",
                "validation": {
                    "groundedness_score": 0.99,
                    "issues": ["internal"],
                },
                "retrieval_retry": {
                    "paths": ["internal"],
                    "initial_score": 0.1,
                },
            },
        },
        include_debug=True,
    )
    assert "debug" not in debug_public
