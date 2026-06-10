"""The /config POST handler must distinguish a validation reject (benign — keep
the existing 200 / "Updated 0/1" contract for blocked path injection) from an
infrastructure save failure on a valid value (must surface as HTTP 500), instead
of collapsing both into a swallowed 200 for path keys."""
from __future__ import annotations

import pytest


def test_path_key_save_failure_returns_500(auth_client_with_routers, monkeypatch):
    from core.app_config import AppConfigManager

    # Valid value (validate_setting True) but persistence fails (set_setting False)
    # → infrastructure failure must be a 500, not a swallowed 200.
    monkeypatch.setattr(AppConfigManager, "set_setting", lambda *a, **k: False)
    monkeypatch.setattr(AppConfigManager, "validate_setting", lambda *a, **k: True)

    r = auth_client_with_routers.post(
        "/config", json={"llm_model_path": "models/llm/ok.gguf"}
    )
    assert r.status_code == 500
    body = r.json()
    assert body["success"] is False
    assert body["error"]["code"] == "INTERNAL_ERROR"


def test_path_key_validation_reject_returns_200_unchanged(
    auth_client_with_routers, monkeypatch
):
    from core.app_config import AppConfigManager

    # Rejected value (validate_setting False) → benign refuse, keep 200 contract.
    monkeypatch.setattr(AppConfigManager, "set_setting", lambda *a, **k: False)
    monkeypatch.setattr(AppConfigManager, "validate_setting", lambda *a, **k: False)

    r = auth_client_with_routers.post(
        "/config", json={"llm_model_path": "C:/Windows/evil.gguf"}
    )
    assert r.status_code == 200
    assert "Updated 0/1" in r.json()["message"]


def test_valid_setting_returns_200(auth_client_with_routers):
    r = auth_client_with_routers.post("/config", json={"theme": "dark"})
    assert r.status_code == 200
    assert "Updated 1/1" in r.json()["message"]
