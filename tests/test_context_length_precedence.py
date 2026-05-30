"""Phase 11 (M5) — n_ctx precedence: env CTX_LEN wins (option A).

Decision (validate 2026-05-30): RAGConfig.CTX_LEN (env) is authoritative;
app_config.json 'context_length' is a fallback consulted only when CTX_LEN is
unset (still at its default). Restores the documented single-source-of-truth.
"""
from __future__ import annotations


class _FakeConfig:
    def __init__(self, ctx_len):
        self.CTX_LEN = ctx_len


class _FakeAppConfig:
    def __init__(self, value):
        self._value = value

    def get_setting(self, key):
        if key == "context_length":
            return self._value
        return None


def test_env_ctx_len_wins_over_app_config():
    from core.model_initializer import resolve_context_length

    # env explicitly set to a non-default value; app_config holds a different one.
    cfg = _FakeConfig(8192)
    app = _FakeAppConfig(4096)
    assert resolve_context_length(cfg, app) == 8192


def test_falls_back_when_primary_unset():
    from core.model_initializer import resolve_context_length, DEFAULT_CTX_LEN

    # env at default (treated as unset) → app_config value is used.
    cfg = _FakeConfig(DEFAULT_CTX_LEN)
    app = _FakeAppConfig(4096)
    assert resolve_context_length(cfg, app) == 4096


def test_default_when_both_unset():
    from core.model_initializer import resolve_context_length, DEFAULT_CTX_LEN

    cfg = _FakeConfig(DEFAULT_CTX_LEN)
    app = _FakeAppConfig(None)
    assert resolve_context_length(cfg, app) == DEFAULT_CTX_LEN


def test_default_constant_matches_config_default():
    # Single-source-of-truth guard: the resolver's default IS config_values'
    # default (same constant, imported — not a duplicated literal).
    from core.model_initializer import DEFAULT_CTX_LEN
    from core.config_values import DEFAULT_CTX_LEN as CFG_DEFAULT

    assert DEFAULT_CTX_LEN == CFG_DEFAULT == 16384


def test_app_config_failure_falls_back_to_env():
    from core.model_initializer import resolve_context_length, DEFAULT_CTX_LEN

    class _Boom:
        def get_setting(self, key):
            raise RuntimeError("config unavailable")

    cfg = _FakeConfig(DEFAULT_CTX_LEN)
    # app_config raises → resolution must not crash; falls back to env default.
    assert resolve_context_length(cfg, _Boom()) == DEFAULT_CTX_LEN
