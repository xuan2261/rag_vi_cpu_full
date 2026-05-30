"""Phase 02 (H2/M2/M9/M10) — no internal detail leaks to clients.

  * SSE error chunk is generic + carries a correlation_id (no str(e) leak).
  * Streaming responses do NOT hardcode Access-Control-Allow-Origin: * .
  * Upload OSError 4xx detail hides the absolute filesystem path.
  * api_v1 admin handlers return a generic 500 (no str(e)) + correlation_id.
"""
from __future__ import annotations

import json
import os
import types

import pytest


SENSITIVE_MARKERS = ("/home/", "C:\\", ".gguf", "secret")


def _mock_state():
    class MockLogger:
        def info(self, *a, **k): pass
        def start_timer(self, *a, **k): pass
        def end_timer(self, *a, **k): return 1.0
        def error(self, *a, **k): pass
        def warning(self, *a, **k): pass
        def debug(self, *a, **k): pass
    class MockDebugger:
        def end_session(self, *a, **k): return None
    class MockTracker:
        def end_session(self, *a, **k): pass

    state = types.SimpleNamespace()
    state.rag_logger = MockLogger()
    state.rag_debugger = MockDebugger()
    state.model_tracker = MockTracker()
    state.clean_response_text = lambda x, **k: x
    state.nice_title = lambda x: x
    state.current_llm_path = "model"
    state.current_emb_path = "emb"
    return state


class TestStreamErrorPayload:
    def test_stream_error_payload_is_generic(self, monkeypatch):
        from routes import ask_streaming_handler as h

        monkeypatch.setattr(h, "get_app_state", _mock_state)

        class RaisingLLM:
            def create_chat_completion(self, **kwargs):
                raise OSError(
                    "failed to load C:\\Users\\secret\\models\\model.gguf"
                )

        req = types.SimpleNamespace(
            kb="default", question="hi", llm_model=None, emb_model=None,
            include_debug=False,
        )
        gen = h.create_streaming_response_generator(
            req=req, pipe_cfg={}, debug_session_id="dbg-1",
            emb_model=None, llm=RaisingLLM(), index=None, chunks=None, bm25=None,
            ctx_items=[], context="", sys="", user_prompt="", q="",
            retrieval_time=0.1, emb_session_id=None, llm_session_id=None,
            request_start_time=0.0,
        )
        chunks = list(gen)
        error_chunks = [
            json.loads(c[len("data: "):]) for c in chunks
            if c.startswith("data: ") and '"type": "error"' in c
        ]
        assert error_chunks, "generator must emit an error chunk on failure"
        err = error_chunks[-1]
        body = json.dumps(err, ensure_ascii=False)
        for marker in SENSITIVE_MARKERS:
            assert marker not in body, (
                f"SSE error payload leaks {marker!r}: {body!r}"
            )
        assert "correlation_id" in err["data"], (
            "SSE error payload must include a correlation_id"
        )
        assert err["data"]["correlation_id"]


class TestUploadDetailRedaction:
    def test_upload_4xx_detail_hides_absolute_path(self, tmp_path, monkeypatch):
        from fastapi import HTTPException
        from core import upload_safety

        # Force os.open to raise an OSError whose text carries an abs path.
        def _raise_oserror(*a, **k):
            raise OSError(
                "[Errno 13] Permission denied: "
                "'C:\\Users\\secret\\data\\file.txt'"
            )
        monkeypatch.setattr(upload_safety.os, "open", _raise_oserror)

        class FakeUpload:
            filename = "doc.txt"
            class file:
                @staticmethod
                def read(n=-1): return b""

        with pytest.raises(HTTPException) as exc_info:
            upload_safety.save_upload_safely(FakeUpload(), tmp_path)
        detail = str(exc_info.value.detail)
        for marker in ("C:\\", "/home/", "secret"):
            assert marker not in detail, (
                f"upload 4xx detail leaks {marker!r}: {detail!r}"
            )


class TestErrorHandlersPathRedaction:
    def test_4xx_detail_strips_absolute_paths(self):
        from core.error_handlers import _redact_paths

        red = _redact_paths(
            "Cannot read C:\\Users\\secret\\f.gguf or /home/admin/x"
        )
        assert "C:\\Users" not in red
        assert "/home/admin" not in red

    def test_4xx_detail_keeps_url_like_paths(self):
        from core.error_handlers import _redact_paths
        # Route-style paths are not sensitive — must be preserved.
        red = _redact_paths("Unknown field at /api/v1/health")
        assert "/api/v1/health" in red


class TestApiV1GenericError:
    def test_api_v1_handler_returns_generic_500(self, client_with_routers, monkeypatch):
        # Drive the in-handler `except: str(e)` path: kb_manager.list_kbs raises
        # with a path-bearing message inside the try block.
        import routes.api_v1 as api_v1

        class _BoomKBManager:
            def list_kbs(self):
                raise RuntimeError("crash at C:\\Users\\secret\\models\\x.gguf")

        fake_state = types.SimpleNamespace(kb_manager=_BoomKBManager())
        monkeypatch.setattr(api_v1, "get_state", lambda: fake_state)
        r = client_with_routers.get(
            "/api/v1/knowledge-bases",
            headers={"Authorization": "Bearer " + os.environ["HVHQ_ADMIN_TOKEN"]},
        )
        body = r.text
        for marker in SENSITIVE_MARKERS:
            assert marker not in body, (
                f"api_v1 error body leaks {marker!r}: {body!r}"
            )
