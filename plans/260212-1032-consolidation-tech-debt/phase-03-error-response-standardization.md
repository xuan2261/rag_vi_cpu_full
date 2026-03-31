# Phase 3: Error Response Standardization

**Priority:** HIGH | **Effort:** 4-6h | **Status:** pending
**Deps:** None - can parallel with Phase 1, 2

---

## Overview

Chuẩn hóa toàn bộ routes sử dụng `error_response()` từ `core/responses.py` thay vì 3 patterns khác nhau. Hiện chỉ `api_v1.py` dùng đúng chuẩn.

## Current State - 3 Inconsistent Patterns

| Pattern | Example | Routes dùng |
|---------|---------|-------------|
| ✅ `error_response(ErrorCode.X, msg)` | `core/responses.py` | `api_v1.py` only |
| ❌ `{"ok": False, "error": str(e)}` | Ad-hoc dict | `knowledge_base.py`, `models.py`, `system_config.py`, `debug.py`, `embedding_migration_routes.py`, `logging_metrics_routes.py` |
| ❌ `raise HTTPException(500, detail=str(e))` | FastAPI exception | `ask.py` (3 endpoints) |

## Target Pattern

Tất cả routes dùng helpers từ `core/responses.py`:

```python
from core.responses import success_response, error_response, ErrorCode

@router.post("/endpoint")
async def handler():
    try:
        result = do_work()
        return success_response(result)
    except ValueError as e:
        return error_response(ErrorCode.VALIDATION_ERROR, str(e), status_code=400)
    except FileNotFoundError as e:
        return error_response(ErrorCode.NOT_FOUND, str(e), status_code=404)
    except Exception as e:
        logger.exception("Unexpected error in /endpoint")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)
```

**QUAN TRỌNG:** Không trả `str(e)` cho 500 errors - chỉ "Internal server error" để tránh leak thông tin.

---

## Related Files

### Source of truth
- `core/responses.py` - ErrorCode, error_response(), success_response()

### Files to modify (sorted by endpoint count)

| File | Current Pattern | Endpoints to fix |
|------|-----------------|------------------|
| `routes/system_config.py` | `{"ok": False}` | 8 |
| `routes/debug.py` | Mixed dict | 6 |
| `routes/knowledge_base.py` | `{"ok": False}` | 5 |
| `routes/embedding_migration_routes.py` | `{"ok": False}` | 8 |
| `routes/models.py` | `{"ok": False}` | 3 |
| `routes/ask.py` | `HTTPException` | 3 |
| `routes/system.py` | `{"ok": False}` | 2 |
| `routes/logging_metrics_routes.py` | `{"ok": False}` | 2 |
| `routes/analytics.py` | Check needed | ~3 |

---

## Implementation Steps

### Step 3.1: Verify `error_response()` supports status_code

Check if `core/responses.py` `error_response()` returns proper HTTP status codes. If not, enhance it:

```python
# core/responses.py - ensure this exists
def error_response(code: str, message: str, details: dict = None, status_code: int = 500):
    """Return standardized error response with proper HTTP status code."""
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "error": {
                "code": code,
                "message": message,
                "details": details,
            },
            "timestamp": datetime.now().isoformat(),
        }
    )
```

### Step 3.2: Migrate each route file

For each file, follow this pattern:

1. Add import: `from core.responses import success_response, error_response, ErrorCode`
2. Replace `return {"ok": True, ...}` → `return success_response({...})`
3. Replace `return {"ok": False, "error": str(e)}` → `return error_response(ErrorCode.X, str(e), status_code=Y)`
4. Replace `raise HTTPException(500, ...)` → `return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)`
5. **Never** return `str(e)` for 500 errors - use generic message

### Step 3.3: Frontend compatibility check

After migration, verify frontend JS handles the new response format:
- `response.success` instead of `response.ok`
- `response.error.message` instead of `response.error`
- Search `static/index.html` for `.ok` references and update

### Mapping Table

| Old Pattern | New Pattern |
|-------------|-------------|
| `{"ok": True, "data": X}` | `success_response(X)` |
| `{"ok": True, **data}` | `success_response(data)` |
| `{"ok": False, "error": str(e)}` | `error_response(ErrorCode.INTERNAL_ERROR, "...", status_code=500)` |
| `{"error": str(e)}` | `error_response(ErrorCode.INTERNAL_ERROR, "...", status_code=500)` |
| `{"success": False, "error": str(e)}` | `error_response(ErrorCode.INTERNAL_ERROR, "...", status_code=500)` |
| `raise HTTPException(400, detail=msg)` | `error_response(ErrorCode.VALIDATION_ERROR, msg, status_code=400)` |
| `raise HTTPException(404, detail=msg)` | `error_response(ErrorCode.NOT_FOUND, msg, status_code=404)` |
| `raise HTTPException(500, detail=msg)` | `error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)` |

---

## Frontend Impact

### Check for `response.ok` usage in frontend
```bash
grep -n "\.ok" static/index.html | grep -v "//.*\.ok" | head -20
grep -n "response\.ok\b" static/index.html
grep -n "data\.ok\b" static/index.html
```

If frontend uses `.ok`, need to update to `.success` or add backward compat in responses.py:
```python
def success_response(data=None):
    return {
        "success": True,
        "ok": True,  # backward compat for frontend
        "data": data,
        "timestamp": datetime.now().isoformat(),
    }
```

---

## Verification

```bash
# 1. Grep for old patterns (should return 0 results)
grep -rn '"ok": False' routes/ --include="*.py"
grep -rn '"ok": True' routes/ --include="*.py"
grep -rn 'HTTPException' routes/ --include="*.py" | grep -v "import"

# 2. Run tests
pytest tests/ -v

# 3. Manual test key endpoints
curl -X POST http://localhost:8686/ask -H "Content-Type: application/json" -d '{"question": "test"}'
curl http://localhost:8686/kbs
curl http://localhost:8686/api/v1/health
```

## Todo

- [ ] Verify/enhance `error_response()` in `core/responses.py`
- [ ] Migrate `routes/system_config.py` (8 endpoints)
- [ ] Migrate `routes/debug.py` (6 endpoints)
- [ ] Migrate `routes/knowledge_base.py` (5 endpoints)
- [ ] Migrate `routes/embedding_migration_routes.py` (8 endpoints)
- [ ] Migrate `routes/models.py` (3 endpoints)
- [ ] Migrate `routes/ask.py` (3 HTTPException → error_response)
- [ ] Migrate `routes/system.py` (2 endpoints)
- [ ] Migrate `routes/logging_metrics_routes.py` (2 endpoints)
- [ ] Migrate `routes/analytics.py` (~3 endpoints)
- [ ] Check & update frontend `.ok` → `.success` if needed
- [ ] Run `pytest tests/ -v` - all tests pass
- [ ] Manual test key endpoints
