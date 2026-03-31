# Phase 4: Exception Handling Improvement

**Priority:** HIGH | **Effort:** 4-6h | **Status:** pending
**Deps:** After Phase 3 (uses same error response patterns)

---

## Overview

Thay thế 100+ bare `except Exception` blocks bằng specific exception types. Đảm bảo mọi exception đều được log, không có silent swallowing.

## Problem Categories

### Category A: `except Exception: pass` (Silent Swallow) - NGHIÊM TRỌNG
Exceptions bị nuốt hoàn toàn, không log, không trace.

| File | Lines | Context |
|------|-------|---------|
| `index_and_run.py` | 65, 227, 234 | Startup errors silently ignored |
| `core/cache.py` | 110 | Hash computation silently fails |
| `core/rag_debugger.py` | 249, 539 | Debug errors swallowed |
| `core/semantic_router.py` | 210 | Router errors swallowed |
| `routes/api_v1.py` | 172, 422, 440 | API errors swallowed |
| `routes/embedding_migration_routes.py` | 241, 259 | Migration errors hidden |
| `routes/ask_streaming_handler.py` | 117 | Streaming time = 0 on error |

### Category B: `except Exception as e` (Too Broad) - CAO
Catch-all thay vì specific types. Thường trả `str(e)` cho client.

| File | Approx Count |
|------|-------------|
| `routes/ask.py` | 7 |
| `routes/debug.py` | 6 |
| `routes/knowledge_base.py` | 5 |
| `routes/system_config.py` | 8 |
| `core/kb_manager.py` | 9 |
| `core/rag_debugger.py` | 8 |
| `core/app_config.py` | 9 |

---

## Implementation Strategy

### Rule 1: Replace `except Exception: pass` with logging
```python
# BEFORE
try:
    do_something()
except Exception:
    pass

# AFTER
try:
    do_something()
except Exception:
    logger.debug("Non-critical: failed to do_something", exc_info=True)
```

### Rule 2: Use specific exceptions where possible
```python
# BEFORE
try:
    config = json.load(f)
except Exception as e:
    return {"ok": False, "error": str(e)}

# AFTER
try:
    config = json.load(f)
except (json.JSONDecodeError, FileNotFoundError) as e:
    logger.warning("Config load failed: %s", e)
    return error_response(ErrorCode.VALIDATION_ERROR, f"Invalid config: {e}", status_code=400)
except Exception as e:
    logger.exception("Unexpected error loading config")
    return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)
```

### Rule 3: Keep `except Exception` for outermost handlers
Top-level route handlers CAN keep `except Exception as e` as last resort, BUT must:
1. Log with `logger.exception()` (includes traceback)
2. Return generic error message (not `str(e)`)

### Rule 4: Never return `str(e)` for 500 errors
```python
# BAD - leaks internal info
return error_response(ErrorCode.INTERNAL_ERROR, str(e))

# GOOD - generic message, details in logs
logger.exception("Unexpected error in /ask")
return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error")
```

---

## Common Exception Mapping

| Context | Specific Exceptions |
|---------|-------------------|
| File I/O | `FileNotFoundError`, `PermissionError`, `IOError` |
| JSON | `json.JSONDecodeError`, `KeyError`, `TypeError` |
| Config | `ValueError`, `KeyError`, `TypeError` |
| Model loading | `FileNotFoundError`, `RuntimeError`, `MemoryError` |
| Search/FAISS | `ValueError`, `RuntimeError` |
| HTTP/API | `ConnectionError`, `TimeoutError`, `HTTPException` |
| Pydantic | `ValidationError` |
| Threading | `RuntimeError`, `TimeoutError` |

---

## Files to Modify (Priority Order)

### High Priority (silent swallows)
1. `routes/api_v1.py` - 3 `except Exception: pass` blocks
2. `core/rag_debugger.py` - 2 `except Exception: pass` blocks
3. `core/semantic_router.py` - 1 `except Exception:` block
4. `core/cache.py` - 1 `except Exception:` in hash
5. `routes/ask_streaming_handler.py` - 1 `except Exception:` time=0

### Medium Priority (too broad)
6. `routes/ask.py` - 7 broad catches
7. `routes/knowledge_base.py` - 5 broad catches
8. `routes/system_config.py` - 8 broad catches
9. `core/kb_manager.py` - 9 broad catches
10. `core/app_config.py` - 9 broad catches

### Lower Priority (infra code, less user-facing)
11. `routes/debug.py` - 6 broad catches
12. `core/rag_debugger.py` - 8 broad catches (remaining)
13. `index_and_run.py` - 3 silent swallows
14. `routes/embedding_migration_routes.py` - 2 silent catches

---

## Verification

```bash
# 1. Count remaining bare exceptions (target: 0 silent, minimal broad)
grep -rn "except Exception:" core/ routes/ --include="*.py" | grep -v "as e" | wc -l
# Target: 0

grep -rn "except Exception:" core/ routes/ --include="*.py" | grep "pass" | wc -l
# Target: 0

# 2. Verify all exceptions are logged
grep -rn "except Exception as e:" core/ routes/ --include="*.py" -A2 | grep -c "logger\."
# Should match count of broad catches

# 3. Run tests
pytest tests/ -v
```

## Todo

- [ ] Fix all `except Exception: pass` blocks (Category A) - add logging
- [ ] Replace broad catches in `routes/api_v1.py` with specific types
- [ ] Replace broad catches in `core/cache.py`
- [ ] Replace broad catches in `routes/ask.py`
- [ ] Replace broad catches in `routes/knowledge_base.py`
- [ ] Replace broad catches in `routes/system_config.py`
- [ ] Replace broad catches in `core/kb_manager.py`
- [ ] Replace broad catches in `core/app_config.py`
- [ ] Verify zero `except Exception: pass` via grep
- [ ] Verify zero `str(e)` returned for 500 errors
- [ ] Run `pytest tests/ -v` - all tests pass
