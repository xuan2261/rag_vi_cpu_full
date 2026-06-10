"""Cache-clear cooldown must return HTTP 429 with the standard error envelope,
not a 500 from an undefined error code."""
from __future__ import annotations

import time


def test_cache_clear_rate_limited_returns_429(auth_client_with_routers):
    import routes.api_v1 as api_v1

    # Force the cooldown window so the next call hits the rate-limit branch
    # deterministically (independent of whether the cache backend is available).
    api_v1._cache_clear_last_call = time.time()

    r = auth_client_with_routers.post("/api/v1/cache/clear")

    assert r.status_code == 429
    body = r.json()
    assert body["success"] is False
    assert body["error"]["code"] == "RATE_LIMITED"


def test_cache_clear_rate_limit_does_not_reset_cooldown(auth_client_with_routers):
    import routes.api_v1 as api_v1

    pinned = time.time()
    api_v1._cache_clear_last_call = pinned

    auth_client_with_routers.post("/api/v1/cache/clear")

    # A throttled call must not advance the cooldown bookkeeping.
    assert api_v1._cache_clear_last_call == pinned
