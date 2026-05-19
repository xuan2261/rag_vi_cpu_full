"""Verify reset_singletons fixture covers ALL singletons in the codebase.

Closes CC7/H8-refac. Adding a new singleton without registering it MUST fail
test_no_undocumented_singletons so the developer remembers to wire it into
the reset chain.
"""
import ast
import importlib
import re
from pathlib import Path

import pytest

from tests.conftest import SINGLETON_RESET_REGISTRY


# Expected default after reset. None for typical clear-on-reset singletons.
EXPECTED_DEFAULT_AFTER_RESET = None


class TestSingletonInventory:
    @pytest.mark.parametrize(
        "module_name, class_name, attr_name", SINGLETON_RESET_REGISTRY
    )
    def test_singleton_reset_after_fixture(
        self, module_name, class_name, attr_name, reset_singletons
    ):
        """After autouse reset_singletons setup, the singleton is cleared."""
        mod = importlib.import_module(module_name)
        target = getattr(mod, class_name) if class_name else mod
        actual = getattr(target, attr_name, "MISSING")
        # Some module-level vars exist as "" (string default). Treat as cleared.
        cleared = actual in (EXPECTED_DEFAULT_AFTER_RESET, "", {}, [])
        assert cleared, (
            f"{module_name}.{class_name or ''}.{attr_name} = {actual!r} "
            f"after reset_singletons (expected {EXPECTED_DEFAULT_AFTER_RESET!r})"
        )

    def test_no_undocumented_singletons(self):
        """Drift check: scan core/*.py and routes/*.py for module-level
        `_<name> = None` patterns and class `_instance` attrs.
        Every match must appear in SINGLETON_RESET_REGISTRY.
        """
        repo_root = Path(__file__).parent.parent
        scan_dirs = [repo_root / "core", repo_root / "routes"]
        registered = set(SINGLETON_RESET_REGISTRY)

        global_singleton_pattern = re.compile(
            r"^(_[a-z_]+|[a-z_]+_(?:manager|instance|tracker|debugger|logger|cache))$"
        )
        suspected: set = set()

        for scan_dir in scan_dirs:
            for py_file in scan_dir.glob("*.py"):
                if py_file.name.startswith("__"):
                    continue
                source = py_file.read_text(encoding="utf-8", errors="ignore")
                try:
                    tree = ast.parse(source)
                except SyntaxError:
                    continue

                module_dotted = f"{scan_dir.name}.{py_file.stem}"

                for node in ast.iter_child_nodes(tree):
                    if isinstance(node, ast.Assign):
                        for target in node.targets:
                            if isinstance(target, ast.Name):
                                name = target.id
                                if global_singleton_pattern.match(name):
                                    val = node.value
                                    if (isinstance(val, ast.Constant)
                                            and val.value is None):
                                        suspected.add((module_dotted, None, name))
                    elif isinstance(node, ast.AnnAssign) and isinstance(
                        node.target, ast.Name
                    ):
                        name = node.target.id
                        if global_singleton_pattern.match(name):
                            val = node.value
                            if val is not None and isinstance(val, ast.Constant) and val.value is None:
                                suspected.add((module_dotted, None, name))
                    elif isinstance(node, ast.ClassDef):
                        for class_node in node.body:
                            if isinstance(class_node, ast.AnnAssign) and isinstance(class_node.target, ast.Name):
                                if class_node.target.id == "_instance":
                                    suspected.add((module_dotted, node.name, "_instance"))
                            elif isinstance(class_node, ast.Assign):
                                for tgt in class_node.targets:
                                    if isinstance(tgt, ast.Name) and tgt.id == "_instance":
                                        suspected.add((module_dotted, node.name, "_instance"))

        # Filter: locks aren't singletons, intentional eager globals (rag_logger,
        # rag_debugger, model_tracker) are reset via .clear() not None — not
        # candidates for the None-default scan to catch anyway.
        suspected = {s for s in suspected if not s[2].endswith("_lock")}

        missing = suspected - registered
        assert not missing, (
            "Singletons detected by AST scan but missing from "
            "SINGLETON_RESET_REGISTRY in tests/conftest.py:\n"
            f"  {sorted(missing)}\n"
            "Add them to the registry + reset chain."
        )
