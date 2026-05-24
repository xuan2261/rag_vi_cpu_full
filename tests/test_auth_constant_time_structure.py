from __future__ import annotations

import ast
import inspect
import pytest
import core.auth as auth_mod

def test_require_admin_has_no_length_branch():
    src = inspect.getsource(auth_mod.require_admin)
    tree = ast.parse(src)
    compare_digest_calls = []
    length_branches = []
    
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func_name = ""
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                func_name = node.func.attr
            if func_name == "compare_digest":
                compare_digest_calls.append(node)
                
        if isinstance(node, ast.If):
            # Kiểm tra xem trong biểu thức điều kiện của câu lệnh If có len(...) hay không
            for child in ast.walk(node.test):
                if isinstance(child, ast.Call) and isinstance(child.func, ast.Name) and child.func.id == "len":
                    length_branches.append(node)
                    
    assert len(length_branches) == 0, (
        f"require_admin must not branch on len(...) - leaks timing. Found {len(length_branches)} branches."
    )
