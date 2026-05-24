from __future__ import annotations

import ast
import inspect
import pytest
import core.auth as auth_mod

def test_auth_constant_time_structural():
    src_admin = inspect.getsource(auth_mod.require_admin)
    tree_admin = ast.parse(src_admin)
    
    src_equal = inspect.getsource(auth_mod.constant_time_equal)
    tree_equal = ast.parse(src_equal)
    
    for name, tree in [("require_admin", tree_admin), ("constant_time_equal", tree_equal)]:
        length_branches = []
        for node in ast.walk(tree):
            if isinstance(node, ast.If):
                for child in ast.walk(node.test):
                    if isinstance(child, ast.Call) and isinstance(child.func, ast.Name) and child.func.id == "len":
                        length_branches.append(node)
        assert len(length_branches) == 0, (
            f"Function {name} must not contain length-comparison If branches to avoid timing leakage."
        )
