"""Phase 01 Cycle 8 -- CORS deny-by-default (closes M3-sec).

Empty/unset HVHQ_CORS_ORIGINS => no CORS header in responses.
Explicit allowlist => only listed origins receive Access-Control-*.
"""
import importlib

import pytest


def _fresh_app(monkeypatch, origins_env=None, **env):
    """Build a fresh app with given env. Forces module-level _config reset."""
    if origins_env is None:
        monkeypatch.delenv("HVHQ_CORS_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("HVHQ_CORS_ORIGINS", origins_env)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    # reset_singletons autouse already cleared module state
    from core.app_factory import create_app
    return create_app(test_mode=True)


class TestCORSDenyByDefault:
    def test_no_env_no_cors_header(self, monkeypatch, tmp_path):
        from fastapi.testclient import TestClient
        app = _fresh_app(
            monkeypatch,
            origins_env=None,
            HVHQ_ADMIN_TOKEN="x" * 48,
            DATA_DIR=str(tmp_path / "data"),
            INDEX_DIR=str(tmp_path / "index"),
        )
        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/", headers={"Origin": "https://attacker.example"})
        # Default: no CORS headers in response
        assert "access-control-allow-origin" not in {k.lower() for k in r.headers}

    def test_explicit_allowlist_allows_listed_origin(self, monkeypatch, tmp_path):
        from fastapi.testclient import TestClient
        app = _fresh_app(
            monkeypatch,
            origins_env="http://internal.hvhq.local",
            HVHQ_ADMIN_TOKEN="x" * 48,
            DATA_DIR=str(tmp_path / "data"),
            INDEX_DIR=str(tmp_path / "index"),
        )
        client = TestClient(app, raise_server_exceptions=False)
        r = client.options(
            "/",
            headers={
                "Origin": "http://internal.hvhq.local",
                "Access-Control-Request-Method": "GET",
            },
        )
        # Allowed origin: starlette echoes it back
        assert r.headers.get("access-control-allow-origin") == "http://internal.hvhq.local"

    def test_explicit_allowlist_denies_other_origin(self, monkeypatch, tmp_path):
        from fastapi.testclient import TestClient
        app = _fresh_app(
            monkeypatch,
            origins_env="http://internal.hvhq.local",
            HVHQ_ADMIN_TOKEN="x" * 48,
            DATA_DIR=str(tmp_path / "data"),
            INDEX_DIR=str(tmp_path / "index"),
        )
        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/", headers={"Origin": "https://attacker.example"})
        assert r.headers.get("access-control-allow-origin") != "https://attacker.example"

    def test_no_wildcard_default(self, monkeypatch, tmp_path):
        """`access-control-allow-origin: *` MUST NOT appear by default."""
        from fastapi.testclient import TestClient
        app = _fresh_app(
            monkeypatch,
            origins_env=None,
            HVHQ_ADMIN_TOKEN="x" * 48,
            DATA_DIR=str(tmp_path / "data"),
            INDEX_DIR=str(tmp_path / "index"),
        )
        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/")
        assert r.headers.get("access-control-allow-origin") != "*"

    def test_startup_warns_when_cors_unset(self, monkeypatch, tmp_path, caplog):
        with caplog.at_level("WARNING"):
            _fresh_app(
                monkeypatch,
                origins_env=None,
                HVHQ_ADMIN_TOKEN="x" * 48,
                DATA_DIR=str(tmp_path / "data"),
                INDEX_DIR=str(tmp_path / "index"),
            )
        assert any(
            "CORS" in r.message and ("disabled" in r.message.lower()
                                      or "deny" in r.message.lower())
            for r in caplog.records
        ), f"Expected startup warning about CORS deny-by-default; got: {[r.message for r in caplog.records]}"

    def test_comma_separated_origins(self, monkeypatch, tmp_path):
        from fastapi.testclient import TestClient
        app = _fresh_app(
            monkeypatch,
            origins_env="http://a.local,http://b.local",
            HVHQ_ADMIN_TOKEN="x" * 48,
            DATA_DIR=str(tmp_path / "data"),
            INDEX_DIR=str(tmp_path / "index"),
        )
        client = TestClient(app, raise_server_exceptions=False)
        r = client.options("/", headers={
            "Origin": "http://b.local",
            "Access-Control-Request-Method": "GET",
        })
        assert r.headers.get("access-control-allow-origin") == "http://b.local"
