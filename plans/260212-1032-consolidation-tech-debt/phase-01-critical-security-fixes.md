# Phase 1: Critical Security Fixes

**Priority:** CRITICAL | **Effort:** 2-3h | **Status:** pending
**Deps:** None - do first

---

## Overview

Fix 2 lỗ hổng bảo mật nghiêm trọng và 2 singleton không thread-safe. Đây là phase quan trọng nhất, phải hoàn thành trước mọi thay đổi khác.

## Key Insights

- `eval()` tại `core/rag_debugger.py:247` cho phép RCE nếu condition bị inject
- `RAGConfig` và `AppState` singleton dùng `__new__` không có lock → race condition
- `pickle.load()` ở 2 vị trí không verify integrity (rủi ro thấp hơn vì internal files)

---

## Task 1.1: Replace `eval()` in rag_debugger.py

### Problem
```python
# core/rag_debugger.py:247
if not eval(bp.condition, {}, kwargs):
    return kwargs.get("return_value")
```
`eval()` thực thi arbitrary Python code. Dù đã giới hạn namespace (`{}` globals), vẫn có thể gọi `__import__()` hoặc dùng các builtin nguy hiểm.

### Solution
Thay bằng safe expression evaluator chỉ hỗ trợ comparison operators.

### Related Files
- `core/rag_debugger.py` (line 244-250)

### Implementation

```python
# core/rag_debugger.py - Replace eval() with safe evaluator

import ast
import operator

# Safe operators whitelist
_SAFE_OPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}

def _safe_eval_condition(condition: str, variables: dict) -> bool:
    """Safely evaluate a simple comparison expression.

    Supports: ==, !=, <, <=, >, >=, is, is not, in, not in
    Variables from kwargs dict only. No function calls allowed.

    Examples:
        "top_k > 5"
        "kb_name == 'default'"
        "score >= 0.5"
    """
    try:
        tree = ast.parse(condition, mode="eval")
        node = tree.body

        # Only allow Compare nodes (a > b, a == b, etc.)
        if isinstance(node, ast.Compare):
            left = _safe_resolve(node.left, variables)
            for op_node, comparator in zip(node.ops, node.comparators):
                right = _safe_resolve(comparator, variables)
                op_func = _SAFE_OPS.get(type(op_node))
                if op_func is None:
                    return True  # Unknown op → don't filter
                if not op_func(left, right):
                    return False
            return True

        # Allow simple Name (truthy check: "enabled")
        if isinstance(node, ast.Name):
            return bool(variables.get(node.id, True))

        # Reject everything else (function calls, subscripts, etc.)
        return True
    except Exception:
        return True  # On error, don't filter (same as before)


def _safe_resolve(node: ast.AST, variables: dict):
    """Resolve AST node to a Python value (names, constants only)."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return variables.get(node.id)
    if isinstance(node, ast.Num):  # Python 3.7 compat
        return node.n
    if isinstance(node, ast.Str):  # Python 3.7 compat
        return node.s
    raise ValueError(f"Unsupported AST node: {type(node).__name__}")
```

### Changes in breakpoint() method
```python
# BEFORE (line 244-250):
if bp.condition:
    try:
        if not eval(bp.condition, {}, kwargs):
            return kwargs.get("return_value")
    except Exception:
        pass

# AFTER:
if bp.condition:
    if not _safe_eval_condition(bp.condition, kwargs):
        return kwargs.get("return_value")
```

---

## Task 1.2: Add threading.Lock to RAGConfig

### Problem
```python
# core/config_values.py:28-32
def __new__(cls, root_path=None):
    if cls._instance is None:          # Thread A checks here
        cls._instance = super().__new__(cls)  # Thread B could also create
        cls._instance._initialized = False
    return cls._instance
```

### Solution
```python
import threading

class RAGConfig:
    _instance: Optional["RAGConfig"] = None
    _lock = threading.Lock()

    def __new__(cls, root_path: Optional[Path] = None):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:  # Double-check
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    @classmethod
    def reset(cls):
        """Reset singleton for testing"""
        with cls._lock:
            cls._instance = None
```

### Related Files
- `core/config_values.py` (line 26-32, add import threading)

---

## Task 1.3: Add threading.Lock to AppState

### Problem
Same race condition pattern as RAGConfig.

### Solution
```python
import threading

class AppState:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    @classmethod
    def reset(cls):
        """Reset singleton for testing"""
        with cls._lock:
            cls._instance = None
```

### Related Files
- `routes/state.py` (line 17-23, add import threading)

---

## Task 1.4: Add pickle safety comment

### Related Files
- `index_and_run.py:201`
- `core/legal_graph.py:337`

### Implementation
Thêm comment cảnh báo tại mỗi `pickle.load()`:
```python
# SECURITY NOTE: Only load pickle files generated by this system.
# Never load pickle from untrusted sources - arbitrary code execution risk.
```
Không cần thay pickle vì files chỉ do system tạo, nhưng document rõ rủi ro.

---

## Verification

```bash
# 1. Grep confirm no eval() left in production code
grep -rn "eval(" core/ routes/ pipelines/ adapters/ --include="*.py" | grep -v "# safe" | grep -v "evaluation"

# 2. Run existing tests
pytest tests/ -v

# 3. Test singleton thread safety (manual)
python -c "
import threading
from core.config_values import RAGConfig
RAGConfig.reset()
results = []
def create(): results.append(id(RAGConfig()))
threads = [threading.Thread(target=create) for _ in range(10)]
for t in threads: t.start()
for t in threads: t.join()
print('Thread-safe:', len(set(results)) == 1)
"
```

## Todo

- [ ] Replace `eval()` with `_safe_eval_condition()` in `core/rag_debugger.py`
- [ ] Add `threading.Lock()` to `RAGConfig` in `core/config_values.py`
- [ ] Add `threading.Lock()` to `AppState` in `routes/state.py`
- [ ] Add safety comments to `pickle.load()` calls
- [ ] Run `pytest tests/ -v` - all 311+ tests pass
- [ ] Verify no `eval()` in production code via grep
