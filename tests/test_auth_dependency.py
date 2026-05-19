"""Phase 01 Cycle 1 — `core.auth.require_admin` Bearer token dependency.

Validates the auth helper directly. Route-level integration is covered by
tests/test_endpoint_auth_gates.py (Cycle 3).
"""
import asyncio
import inspect

import pytest
from fastapi import HTTPException


def _call_require_admin(authorization=None):
    """Invoke require_admin as FastAPI would (it can be sync or async)."""
    from core.auth import require_admin
    result = require_admin(authorization=authorization)
    if inspect.iscoroutine(result):
        result = asyncio.get_event_loop().run_until_complete(result)
    return result


class TestAuthDependency:
    def test_missing_token_raises_503_when_env_unset(self, monkeypatch):
        monkeypatch.delenv("HVHQ_ADMIN_TOKEN", raising=False)
        with pytest.raises(HTTPException) as exc:
            _call_require_admin(authorization=None)
        assert exc.value.status_code == 503

    def test_missing_authorization_header_returns_401(self, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        with pytest.raises(HTTPException) as exc:
            _call_require_admin(authorization=None)
        assert exc.value.status_code == 401

    def test_wrong_token_returns_403(self, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        with pytest.raises(HTTPException) as exc:
            _call_require_admin(authorization="Bearer " + "y" * 48)
        assert exc.value.status_code == 403

    def test_correct_token_passes(self, monkeypatch):
        token = "x" * 48
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", token)
        # Should not raise
        _call_require_admin(authorization=f"Bearer {token}")

    def test_token_compare_uses_hmac_compare_digest(self):
        from core import auth
        source = inspect.getsource(auth)
        assert "compare_digest" in source, \
            "core/auth.py must use hmac.compare_digest for timing-safe compare"

    def test_short_token_at_boot_refuses(self, monkeypatch):
        """validate_token_strength raises when token < 32 chars."""
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "short")
        from core.auth import validate_token_strength
        with pytest.raises(RuntimeError):
            validate_token_strength()

    def test_empty_token_at_boot_logs_disabled(self, monkeypatch, caplog):
        """Empty token => warning log, NOT exception (admin disabled mode)."""
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "")
        from core.auth import validate_token_strength
        with caplog.at_level("WARNING"):
            validate_token_strength()  # must not raise
        assert any("DISABLED" in r.message for r in caplog.records)

    def test_long_token_at_boot_logs_enabled(self, monkeypatch, caplog):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        from core.auth import validate_token_strength
        with caplog.at_level("INFO"):
            validate_token_strength()
        assert any("ENABLED" in r.message and "len=48" in r.message
                   for r in caplog.records)
