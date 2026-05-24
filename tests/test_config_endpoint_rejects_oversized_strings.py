"""Phase 02 TDD: test config endpoint rejects oversized strings (e.g. paths > 4096 chars)."""
from __future__ import annotations

import pytest


def test_config_rejects_path_over_4096_chars(auth_client_with_routers):
    # Đường dẫn model > 4096 chars bị chặn với 422
    long_path = "a" * 4097
    r = auth_client_with_routers.post("/config", json={"llm_model_path": long_path})
    assert r.status_code == 422
