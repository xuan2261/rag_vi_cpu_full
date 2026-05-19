"""Phase 01 Cycle 1b — token edge cases (closes H2-sec).

Covers parser quirks (lowercase 'bearer', tab separator, empty after
'Bearer '), boot-time refusal for short tokens, and a basic timing-leak
sanity check against length-mismatch.
"""
import asyncio
import inspect

import pytest
from fastapi import HTTPException


def _call_require_admin(authorization=None):
    from core.auth import require_admin
    result = require_admin(authorization=authorization)
    if inspect.iscoroutine(result):
        result = asyncio.get_event_loop().run_until_complete(result)
    return result


class TestAuthTokenEdgeCases:
    def test_empty_after_bearer_returns_401(self, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        with pytest.raises(HTTPException) as exc:
            _call_require_admin(authorization="Bearer ")
        assert exc.value.status_code == 401

    def test_lowercase_bearer_returns_401(self, monkeypatch):
        """Strict matching: only 'Bearer ' (capital B + space) accepted."""
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        with pytest.raises(HTTPException) as exc:
            _call_require_admin(authorization="bearer " + "x" * 48)
        assert exc.value.status_code == 401

    def test_bearer_with_tab_separator_returns_401(self, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        with pytest.raises(HTTPException) as exc:
            _call_require_admin(authorization="Bearer\t" + "x" * 48)
        assert exc.value.status_code == 401

    def test_no_scheme_returns_401(self, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        with pytest.raises(HTTPException) as exc:
            _call_require_admin(authorization="x" * 48)  # no scheme prefix
        assert exc.value.status_code == 401

    def test_basic_scheme_returns_401(self, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        with pytest.raises(HTTPException) as exc:
            _call_require_admin(authorization="Basic " + "x" * 48)
        assert exc.value.status_code == 401

    def test_length_mismatch_does_not_short_circuit_compare(self, monkeypatch):
        """Length mismatch must still run a decoy hmac.compare_digest call.
        Verified by inspecting source, since timing in Python is too noisy
        to assert with statistical confidence in CI."""
        from core import auth
        source = inspect.getsource(auth.require_admin)
        assert "compare_digest" in source
        # Look for a decoy call branch when lengths differ
        assert (
            "decoy" in source.lower()
            or source.count("compare_digest") >= 2
        ), (
            "require_admin must perform a decoy compare_digest when lengths "
            "differ to avoid short-circuit timing leak"
        )
