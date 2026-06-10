"""Both error envelopes must expose a consistent top-level key set.

`core.responses.error_response` carried `timestamp` + `request_id`, while
`core.error_handlers._envelope` carried `correlation_id` but neither of those.
Clients couldn't rely on a stable error shape across the two code paths. Keys
are ADDED to align (existing keys are preserved): error_response gains
`correlation_id`; _envelope gains `timestamp` + `request_id`.
"""

from __future__ import annotations

import json

from core.responses import error_response


_SHARED_KEYS = {"success", "data", "error", "timestamp", "request_id", "correlation_id"}


def _envelope_body():
    from core.error_handlers import _envelope

    resp = _envelope("INTERNAL_ERROR", "boom", 500, "cid-123")
    return json.loads(bytes(resp.body))


def test_error_response_has_shared_keys():
    body = error_response("BAD", "nope", request_id="rid-1")
    assert _SHARED_KEYS.issubset(set(body.keys())), (
        f"error_response missing keys: {_SHARED_KEYS - set(body.keys())}"
    )


def test_handler_envelope_has_shared_keys():
    body = _envelope_body()
    assert _SHARED_KEYS.issubset(set(body.keys())), (
        f"_envelope missing keys: {_SHARED_KEYS - set(body.keys())}"
    )


def test_both_envelopes_share_same_top_level_keys():
    resp_keys = set(error_response("BAD", "nope", request_id="rid-1").keys())
    env_keys = set(_envelope_body().keys())
    assert resp_keys == env_keys, (
        f"envelope key drift: only-in-response={resp_keys - env_keys}, "
        f"only-in-handler={env_keys - resp_keys}"
    )


def test_handler_envelope_correlation_id_preserved():
    body = _envelope_body()
    assert body["correlation_id"] == "cid-123"
    # request_id mirrors correlation_id for the handler path.
    assert body["request_id"] == "cid-123"
    assert body["error"]["code"] == "INTERNAL_ERROR"
