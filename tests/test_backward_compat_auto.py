"""AST-scan all tests/test_*.py for `from core.X import Y` imports;
every imported symbol must remain importable after any refactor.

Closes M2/C5-refac (auto-gen compat surface, ~30 imports vs 7 hand-listed).
"""
import ast
import importlib
from pathlib import Path

import pytest


def _collect_imports_from_tests():
    """Scan tests/test_*.py for `from core.X import Y` and `from routes.X import Y`."""
    imports: dict[str, set[str]] = {}
    tests_dir = Path(__file__).parent
    for test_file in tests_dir.glob("test_*.py"):
        try:
            tree = ast.parse(test_file.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if node.module.startswith(("core.", "routes.", "adapters.", "pipelines.")):
                    imports.setdefault(node.module, set()).update(
                        a.name for a in node.names if a.name != "*"
                    )
    return imports


class TestBackwardCompatAuto:
    def test_all_test_imports_resolve(self):
        """Every symbol imported by any test file must still be importable."""
        broken: list[str] = []
        for module, symbols in _collect_imports_from_tests().items():
            try:
                mod = importlib.import_module(module)
            except ImportError as exc:
                broken.append(f"{module}: import failed ({exc})")
                continue
            for sym in symbols:
                if not hasattr(mod, sym):
                    broken.append(f"{module}.{sym} no longer importable")
        assert not broken, (
            "Backward-compat regressions detected:\n  - " + "\n  - ".join(broken)
        )

    def test_collect_finds_at_least_one_import(self):
        """Sanity: scanner discovers core.* imports across the test suite."""
        imports = _collect_imports_from_tests()
        assert imports, "Expected at least one core.* import across tests/"
        total = sum(len(syms) for syms in imports.values())
        assert total >= 5, f"Suspiciously low import count: {total} symbols"
