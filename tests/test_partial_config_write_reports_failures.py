"""A mid-loop infra failure on a multi-key /config write must report progress.

The handler applies settings one by one and raises HTTP 500 on the first
value that validates but fails to persist. Earlier keys are already written,
so the client is left guessing which succeeded. The 500 body must report the
keys that were persisted before the failure so the caller can reconcile.

Existing single-key 500/reject/200 contracts must stay intact.
"""

from __future__ import annotations

import pytest


def test_partial_write_500_reports_succeeded_keys(auth_client_with_routers, monkeypatch):
    from core.app_config import AppConfigManager

    # "theme" persists; "context_length" validates but fails to persist.
    def fake_set(self, key, value):
        return key == "theme"

    def fake_validate(self, key, value):
        return True

    monkeypatch.setattr(AppConfigManager, "set_setting", fake_set)
    monkeypatch.setattr(AppConfigManager, "validate_setting", fake_validate)

    r = auth_client_with_routers.post(
        "/config", json={"theme": "dark", "context_length": 4096}
    )
    assert r.status_code == 500
    body = r.json()
    assert body["success"] is False
    assert body["error"]["code"] == "INTERNAL_ERROR"
    # The 500 must surface which keys were already persisted.
    details = body["error"].get("details") or {}
    assert "theme" in (details.get("saved_keys") or [])
