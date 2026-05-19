"""Cycle 5 — Drop /debug-files static mount, serve via authed endpoint (Phase 01).

Closes:
  H3-sec — `app.mount("/debug-files", StaticFiles(...))` in app_factory exposes
            the entire debug/ directory without authentication. Move to a
            controlled FileResponse endpoint with safe_join validation.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient


class TestDebugFilesStaticMountRemoved:
    def test_no_debug_files_mount_even_with_debug_dir_provided(self, tmp_path, monkeypatch):
        """Even when debug_dir is provided to create_app, /debug-files MUST NOT mount."""
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        from core.app_factory import create_app

        debug_dir = tmp_path / "debug"
        debug_dir.mkdir()
        (debug_dir / "leak.json").write_text('{"secret": "value"}', encoding="utf-8")

        app = create_app(debug_dir=debug_dir, test_mode=True)
        for route in app.routes:
            path = getattr(route, "path", "")
            name = getattr(route, "name", "")
            assert not path.startswith("/debug-files"), f"Found mount at {path}"
            assert name != "debug-files", f"Found mount named {name}"

    def test_debug_files_url_returns_404(self, client):
        """The legacy /debug-files/{file} URL must return 404 (not the file)."""
        r = client.get("/debug-files/whatever.json")
        assert r.status_code == 404


class TestAuthedDebugFilesEndpoint:
    @pytest.fixture
    def debug_file(self):
        debug_dir = Path(__file__).parent.parent / "debug"
        debug_dir.mkdir(exist_ok=True)
        f = debug_dir / "test_session_authed_xyz.json"
        f.write_text('{"session_id": "xyz", "ok": true}', encoding="utf-8")
        yield f
        f.unlink(missing_ok=True)

    def test_get_existing_debug_file(self, auth_client_with_routers, debug_file):
        r = auth_client_with_routers.get(f"/debug/files/{debug_file.name}")
        assert r.status_code == 200
        assert r.json() == {"session_id": "xyz", "ok": True}

    def test_nonexistent_file_returns_404(self, auth_client_with_routers):
        r = auth_client_with_routers.get("/debug/files/this_does_not_exist.json")
        assert r.status_code == 404

    def test_traversal_url_encoded_rejected(self, auth_client_with_routers):
        r = auth_client_with_routers.get("/debug/files/..%2F..%2Fetc%2Fpasswd")
        assert r.status_code in (400, 404)
        assert "root:" not in r.text

    def test_traversal_raw_rejected(self, auth_client_with_routers):
        r = auth_client_with_routers.get("/debug/files/../app_factory.py")
        assert r.status_code in (400, 404)
        assert "FastAPI" not in r.text

    def test_non_json_extension_rejected(self, auth_client_with_routers, debug_file):
        """Only *.json files served — block .py / .env / .log etc."""
        r = auth_client_with_routers.get("/debug/files/.env")
        assert r.status_code in (400, 404)

    def test_list_files_url_points_to_authed_path(self, auth_client_with_routers, debug_file):
        """api_list_debug_files 'url' must point to /debug/files/{name}, not /debug-files/{name}."""
        r = auth_client_with_routers.get("/debug/files")
        assert r.status_code == 200
        files = r.json().get("files", [])
        target = next((f for f in files if f["filename"] == debug_file.name), None)
        assert target is not None, f"Test file not in list: {[f['filename'] for f in files]}"
        assert target["url"] == f"/debug/files/{debug_file.name}"
        assert "/debug-files/" not in target["url"]
