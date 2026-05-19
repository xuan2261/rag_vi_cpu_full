"""Verify create_app(test_mode=True) preserves all security-critical layers.

Closes CC6/H7-refac. test_mode MAY skip optional StaticFiles mounts and
lazy-loading optimisations, but MUST NOT skip middleware, exception
handlers, or any router. Drift here would silently make Phase 01 auth
tests pass for the wrong reason.
"""


class TestAppFactoryTestMode:
    def _build(self, **kwargs):
        from core.app_factory import create_app
        return create_app(**kwargs)

    def test_middleware_stack_identical(self, tmp_path):
        prod_app = self._build(test_mode=False, static_dir=tmp_path / "static_a")
        test_app = self._build(test_mode=True)
        prod_mw = [type(m).__name__ for m in prod_app.user_middleware]
        test_mw = [type(m).__name__ for m in test_app.user_middleware]
        assert prod_mw == test_mw, (
            f"test_mode skips middleware: prod={prod_mw}, test={test_mw}"
        )

    def test_exception_handlers_identical(self, tmp_path):
        prod_app = self._build(test_mode=False, static_dir=tmp_path / "static_b")
        test_app = self._build(test_mode=True)
        prod_handlers = set(prod_app.exception_handlers.keys())
        test_handlers = set(test_app.exception_handlers.keys())
        assert prod_handlers == test_handlers

    def test_only_static_mounts_may_differ(self, tmp_path):
        """Allowed difference between modes: /static mount only.

        /debug-files is intentionally never mounted (Phase 01 Cycle 5 — the
        unauthenticated static mount was the H3-sec leak). Debug JSONs are
        served by the authed /debug/files/{name} endpoint instead.
        """
        prod_app = self._build(test_mode=False, static_dir=tmp_path / "static_c")
        test_app = self._build(test_mode=True)
        prod_routes = {getattr(r, "path", None) for r in prod_app.routes}
        test_routes = {getattr(r, "path", None) for r in test_app.routes}
        diff = (prod_routes - test_routes) | (test_routes - prod_routes)
        diff.discard(None)
        allowed_static = {"/static"}
        unexpected = diff - allowed_static
        assert not unexpected, (
            f"test_mode skips non-static routes (forbidden): {unexpected}"
        )

    def test_test_mode_returns_fastapi_app(self):
        from fastapi import FastAPI
        app = self._build(test_mode=True)
        assert isinstance(app, FastAPI)

    def test_test_mode_skips_static_mount_when_dir_missing(self, tmp_path):
        """test_mode=True with no static_dir given MUST NOT raise."""
        app = self._build(test_mode=True)
        # No exception means the test_mode contract is honored
        assert app is not None
