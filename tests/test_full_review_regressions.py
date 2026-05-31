from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

import pytest


def test_public_ask_ignores_model_override_paths(monkeypatch):
    from routes.ask import AskReq, api_ask
    import routes.ask as ask_mod
    from routes.state import AppState, get_app_state

    class FakeLogger:
        def start_timer(self, *a, **k): pass
        def end_timer(self, *a, **k): return 0.01
        def info(self, *a, **k): pass
        def warning(self, *a, **k): pass
        def error(self, *a, **k): pass
        def step_debugging(self, *a, **k): pass
        def track_metric(self, *a, **k): pass
        def llm_generation(self, *a, **k): pass
        def get_system_info(self): return {}

    class FakeDebugger:
        def start_session(self): return "dbg"
        def breakpoint(self, *a, **k): pass
        def end_session(self, *a, **k): return None

    class FakeTracker:
        def register_model(self, *a, **k): return "model"
        def start_session(self, *a, **k): return "sess"
        def end_session(self, *a, **k): return {}

    class FakeRequest:
        client = type("Client", (), {"host": "127.0.0.1"})()

    monkeypatch.setattr(ask_mod, "_acquire_rate_limit_sync", lambda _request, _state: None)
    AppState.reset()
    state = get_app_state()
    state.set_rag_logger(FakeLogger())
    state.set_rag_debugger(FakeDebugger())
    state.set_model_tracker(FakeTracker())
    state.set_current_llm_path("default-llm")
    state.set_current_emb_path("default-emb")
    state.set_normalize_text(lambda value: value)
    state.set_try_canonical_answer(lambda _q, _emb: "canonical")

    emb_calls = []
    state.set_emb_loader(lambda path=None: emb_calls.append(path) or object())
    state.set_llm_loader(lambda path=None: object())

    response = api_ask(
        AskReq(question="ping", emb_model="C:/outside/embedding"),
        FakeRequest(),
    )

    assert response["mode"] == "canonical"
    assert emb_calls[-1] is None


def test_api_v1_full_health_requires_admin(client_with_routers):
    response = client_with_routers.get("/api/v1/health")
    assert response.status_code in (401, 503)
    assert ".gguf" not in response.text
    assert "C:\\" not in response.text


def test_kb_upload_preserves_upload_validation_status(auth_client_with_routers):
    response = auth_client_with_routers.post(
        "/kbs/default/upload",
        files={"file": ("evil.exe", b"MZbad", "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "Extension" in response.text


def test_session_stats_requires_admin(client_with_routers):
    response = client_with_routers.get("/ask/sessions/stats")
    assert response.status_code in (401, 503)


def test_sqlite_clear_and_delete_remove_persisted_messages(tmp_path):
    from core.conversation_memory import ConversationManager
    from core.shared_store import init_schema

    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    manager = ConversationManager(db_path=str(db_path), cleanup_interval=3600)
    try:
        session_id = "sqlite-clear-delete"
        manager.save_exchange(session_id, "q1", "a1")
        assert len(manager.get_history(session_id)) == 2

        assert manager.clear_session_history(session_id) is True
        assert manager.get_history(session_id) == []

        manager.save_exchange(session_id, "q2", "a2")
        assert manager.delete_session(session_id) is True
        assert manager.get_history(session_id) == []

        with sqlite3.connect(db_path) as conn:
            session_rows = conn.execute(
                "SELECT count(*) FROM conversation_sessions WHERE session_id=?",
                (session_id,),
            ).fetchone()[0]
            message_rows = conn.execute(
                "SELECT count(*) FROM conversation_messages WHERE session_id=?",
                (session_id,),
            ).fetchone()[0]
        assert session_rows == 0
        assert message_rows == 0
    finally:
        manager.shutdown()


def test_analytics_flush_is_serialized(tmp_path, monkeypatch):
    from core.analytics_store import AnalyticsBuffer
    from core.shared_store import init_schema
    import core.analytics_store as store_mod

    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)
    buffer = AnalyticsBuffer(db_path, flush_interval=3600)
    try:
        buffer.record(
            event_type="ask",
            question_hash="h1",
            kb="default",
            response_time=1.0,
            payload={"x": 1},
        )
        real_open = store_mod.open_telemetry_connection

        def delayed_open(path):
            time.sleep(0.05)
            return real_open(path)

        monkeypatch.setattr(store_mod, "open_telemetry_connection", delayed_open)
        results = []

        def run_flush():
            results.append(buffer.flush())

        threads = [threading.Thread(target=run_flush) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)

        with sqlite3.connect(db_path) as conn:
            row_count = conn.execute("SELECT count(*) FROM analytics_events").fetchone()[0]
        assert sorted(results) == [0, 1]
        assert row_count == 1
    finally:
        buffer.shutdown(deadline_s=0.1)


def test_model_performance_tracker_session_ids_do_not_collide_same_millisecond(tmp_path, monkeypatch):
    import core.model_performance_tracker as tracker_mod
    from core.model_performance_tracker import ModelInfo, ModelPerformanceTracker

    tracker = ModelPerformanceTracker(str(tmp_path / "perf.json"))
    model_id = tracker.register_model(
        ModelInfo(name="m", path="p", type="llm", size_bytes=1)
    )
    monkeypatch.setattr(tracker_mod.time, "time", lambda: 12345.678)

    session_ids = [tracker.start_session(model_id, "generation") for _ in range(5)]

    assert len(set(session_ids)) == 5
    assert len(tracker.active_sessions) == 5


def test_init_app_state_wires_auto_routing_companions():
    from routes.state import AppState, init_app_state

    class FakeEmbedding:
        def encode(self, text):
            return [0.1, 0.2, 0.3]

    class FakeKBManager:
        def list_kbs(self): return []
        def get_descriptor(self, _kb): return None
        def get_kb_info(self, _kb): return None

    AppState.reset()
    state = init_app_state(
        emb_loader=lambda _path=None: FakeEmbedding(),
        kb_manager=FakeKBManager(),
        current_emb_path="missing-model",
    )

    assert state.kb_router is not None
    assert state.session_kb_store is not None
    assert state.chitchat_gate is not None


def test_static_pages_do_not_reintroduce_reviewed_xss_sinks():
    index_html = Path("static/index.html").read_text(encoding="utf-8")
    debug_html = Path("static/enhanced_debug_dashboard.html").read_text(encoding="utf-8")

    assert "${kb.display_name || kb.name}" not in index_html
    assert "${metadata.description || \"N/A\"}" not in index_html
    assert "/debug-files/" not in debug_html
    assert ".document.write(" not in debug_html
