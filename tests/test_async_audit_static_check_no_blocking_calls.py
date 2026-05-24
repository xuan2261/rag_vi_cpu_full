import ast
import pathlib

BLOCKING_MODULES = {
    "core.analytics_store",
    "core.app_config_store",
    "core.model_metrics_store",
    "core.model_state_store",
    "core.shared_store",
    "core.rate_limit",
    "core.model_performance_tracker",
}

def _is_to_thread_call(call: ast.Call) -> bool:
    """Check if the call is wrapped by asyncio.to_thread or to_thread_safe."""
    fn = call.func
    if isinstance(fn, ast.Attribute) and fn.attr in ("to_thread", "to_thread_safe"):
        return True
    if isinstance(fn, ast.Name) and fn.id == "to_thread_safe":
        return True
    return False

def _module_of(name: str, imports: dict) -> str | None:
    """Resolve a top-level name to the source module via this file's imports."""
    return imports.get(name)

def collect_async_calls(file: pathlib.Path):
    try:
        tree = ast.parse(file.read_text(encoding="utf-8"))
    except Exception:
        return
        
    imports: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                imports[alias.asname or alias.name] = node.module
        elif isinstance(node, ast.Import):
            for alias in node.names:
                imports[alias.asname or alias.name.split(".")[0]] = alias.name
                
    for node in ast.walk(tree):
        if not isinstance(node, ast.AsyncFunctionDef):
            continue
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Call):
                continue
            if _is_to_thread_call(sub):
                continue  # transparent: the inner positional arg has been delegated
                
            fn = sub.func
            # Module-qualified attribute call: store.set_config_atomic(...)
            if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
                if fn.attr == "ModelInfo":
                    continue
                mod = _module_of(fn.value.id, imports)
                if mod in BLOCKING_MODULES:
                    yield (file.name, node.name, sub.lineno, fn.attr, mod)
            # Aliased import call: cfg(...) where from core.app_config_store import set_config_atomic as cfg
            elif isinstance(fn, ast.Name):
                if fn.id == "ModelInfo":
                    continue
                mod = _module_of(fn.id, imports)
                if mod in BLOCKING_MODULES:
                    yield (file.name, node.name, sub.lineno, fn.id, mod)

def test_no_unwrapped_blocking_calls_in_async_routes():
    findings = []
    # Scan all python files in routes/
    routes_dir = pathlib.Path(__file__).parent.parent / "routes"
    for f in routes_dir.rglob("*.py"):
        findings.extend(list(collect_async_calls(f)))
        
    assert not findings, "unwrapped blocking call in async handler:\n" + "\n".join(map(str, findings))
