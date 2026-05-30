"""Phase 08 — heavy admin ops (/build-index, /fix-all) run in the background so
the single worker stays responsive. /build-index is per-kb_name single-flight
(mirrors go-live's kb_name keying, NO job_id) on an executor ISOLATED from the
go-live descriptor pool. Failure → 'failed' status with no str(e) leak.
"""
from __future__ import annotations

import os
import threading
import time

import pytest


def _auth(client):
    return {"Authorization": "Bearer " + os.environ["HVHQ_ADMIN_TOKEN"]}


class TestBuildIndexBackgrounding:
    def test_build_index_returns_immediately(self, client_with_routers, monkeypatch):
        import routes.knowledge_base as kb

        gate = threading.Event()

        def slow_build(kb_name):
            gate.wait(timeout=5)
            return 7

        monkeypatch.setattr(kb, "build_index_for_kb", slow_build)

        t0 = time.time()
        r = client_with_routers.post("/build-index?kb=default", headers=_auth(client_with_routers))
        elapsed = time.time() - t0
        assert r.status_code == 202, r.text
        assert elapsed < 2.0, f"POST blocked for {elapsed:.1f}s — not backgrounded"
        body = r.json()
        assert body.get("state") in ("running", "pending")
        gate.set()

    def test_build_index_reaches_done(self, client_with_routers, monkeypatch):
        import routes.knowledge_base as kb
        monkeypatch.setattr(kb, "build_index_for_kb", lambda kb_name: 42)

        r = client_with_routers.post("/build-index?kb=default", headers=_auth(client_with_routers))
        assert r.status_code == 202

        # Poll until terminal.
        for _ in range(50):
            s = client_with_routers.get("/build-index/status?kb=default", headers=_auth(client_with_routers))
            assert s.status_code == 200
            if s.json().get("state") == "done":
                assert s.json().get("chunks") == 42
                break
            time.sleep(0.05)
        else:
            pytest.fail("build never reached done")

    def test_second_build_same_kb_is_single_flight(self, client_with_routers, monkeypatch):
        import routes.knowledge_base as kb

        gate = threading.Event()
        calls = {"n": 0}

        def slow_build(kb_name):
            calls["n"] += 1
            gate.wait(timeout=5)
            return 1

        monkeypatch.setattr(kb, "build_index_for_kb", slow_build)

        r1 = client_with_routers.post("/build-index?kb=default", headers=_auth(client_with_routers))
        r2 = client_with_routers.post("/build-index?kb=default", headers=_auth(client_with_routers))
        assert r1.status_code == 202 and r2.status_code == 202
        gate.set()
        # Let the single in-flight build finish.
        for _ in range(50):
            s = client_with_routers.get("/build-index/status?kb=default", headers=_auth(client_with_routers))
            if s.json().get("state") == "done":
                break
            time.sleep(0.05)
        assert calls["n"] == 1, (
            f"build ran {calls['n']} times — second POST not single-flighted"
        )

    def test_failed_rebuild_reports_failed_status_generic(self, client_with_routers, monkeypatch):
        import routes.knowledge_base as kb

        def boom(kb_name):
            raise RuntimeError("crash at C:\\Users\\secret\\models\\x.gguf")

        monkeypatch.setattr(kb, "build_index_for_kb", boom)
        r = client_with_routers.post("/build-index?kb=default", headers=_auth(client_with_routers))
        assert r.status_code == 202

        for _ in range(50):
            s = client_with_routers.get("/build-index/status?kb=default", headers=_auth(client_with_routers))
            body = s.json()
            if body.get("state") == "failed":
                serialized = s.text
                assert "C:\\" not in serialized, "failed status leaked an absolute path"
                assert "secret" not in serialized
                break
            time.sleep(0.05)
        else:
            pytest.fail("failed build never reached failed status")


class TestFixAllBackgrounding:
    def test_fix_all_returns_immediately(self, client_with_routers, monkeypatch):
        import routes.embedding_migration_routes as emr
        from routes.state import get_app_state

        # /fix-all must enumerate KBs + check consistency before scheduling
        # rebuilds, so it needs a kb_manager. Provide a fake reporting one
        # inconsistent KB to force a background rebuild (the path under test).
        class _FakeKBManager:
            def list_kbs(self):
                return ["default"]

            def check_embedding_consistency(self, kb_name, current_model):
                return {"consistent": False, "message": "stale"}

        get_app_state().set_kb_manager(_FakeKBManager())

        gate = threading.Event()

        def slow_build(kb_name):
            gate.wait(timeout=5)
            return 1

        monkeypatch.setattr(emr, "build_index_for_kb", slow_build)

        t0 = time.time()
        r = client_with_routers.post(
            "/embedding/consistency/fix-all", headers=_auth(client_with_routers)
        )
        elapsed = time.time() - t0
        assert r.status_code in (202, 200), r.text
        assert elapsed < 2.0, f"fix-all blocked for {elapsed:.1f}s — not backgrounded"
        gate.set()
