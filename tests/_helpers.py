"""Reusable assertion helpers for the test suite."""


def assert_endpoint_requires_auth(client, method: str, path: str, **kwargs):
    """Assert endpoint returns 401.

    Status semantics:
      - 401: auth required, not provided/invalid (correct)
      - 403: auth ran but rejected (means auth ran — wrong shape for this check)
      - 422: body validation ran BEFORE auth — auth bypass risk
    """
    response = client.request(method, path, **kwargs)
    assert response.status_code == 401, (
        f"{method} {path} returned {response.status_code}, expected 401 "
        f"(403 = auth ran but rejected; 422 = body validated before auth — both wrong)"
    )


def make_admin_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def wait_for_condition(fn, timeout: float = 5.0, interval: float = 0.1) -> bool:
    """Poll fn() until truthy or timeout. Returns whether the condition held."""
    import time
    deadline = time.time() + timeout
    while time.time() < deadline:
        if fn():
            return True
        time.sleep(interval)
    return False
