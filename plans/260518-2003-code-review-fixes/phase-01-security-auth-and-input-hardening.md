---
phase: 1
title: "Security: Auth + Path Hardening + Cleanup"
status: pending
priority: P1
effort: "2-3 weeks"
dependencies: [0]
revised: 2026-05-18
revisions:
  - "+1 week: route enumeration drift-proof auth (H1-sec), info-disclosure gating (H4-sec), drop /debug-files static mount (H3-sec), token boot guard (H2-sec), Windows path-traversal payloads (H6-sec), /upload size+MIME+TOCTOU (H5-sec), output sanitization for stored XSS (H9-sec), log PII redaction (H10-sec), pickle disable in experiments (H11-sec), SSE concurrency cap (H12-sec), CORS deny-by-default (M3-sec)"
---

# Phase 01: Security — Auth + Path Hardening + Error Sanitization + Cleanup

## Overview

Đóng tất cả security blockers. LAN nội bộ HVHQ + multi-worker → cần real auth (Bearer token), không thể dùng localhost gate. Path traversal trong upload/delete pair với arbitrary model load để tạo RCE chain. Combined fix với CORS + error sanitization + debug PII toggle + dead code cleanup + legal_graph move.

**TDD-first:** Mỗi finding phải có failing test trước, then fix passes test.

**Red-team revisions (2026-05-18):** Original plan closed *headline* surface (per-endpoint Depends, Path.resolve+is_relative_to). Reviewer found 12 critical/medium gaps exploitable by LAN insider. This revision adds 6 NEW TDD cycles + extends 4 existing to address them.

## Requirements

### Functional
- Tất cả mutation endpoints reject request không có valid Bearer token (return 401 — NOT 403/422 to avoid body validation short-circuit)
- **NEW: Drift-proof auth enforcement** — apply `dependencies=[Depends(require_admin)]` at router level (whole-router gate); add `tests/test_auth_route_enumeration.py` walking `app.routes` at runtime
- **NEW: Info-disclosure routes auth-gated or redacted** (`/system/status`, `/api/analytics/recent|popular-words|timeseries`, `/prompts/`, `/config/export|backup`, `/embedding/consistency/*`, `/migration/*`, `/performance/*`)
- `/ask` và `/ask/stream` vẫn public (UX) nhưng rate-limit per IP + concurrency semaphore
- Path traversal blocked trên upload, delete, model load (resolve+is_relative_to + Windows-specific payloads)
- **NEW: `/upload` hardened** — size cap (50MB before parse), MIME sniff, extension allowlist, TOCTOU-safe O_EXCL create
- **NEW: Output sanitization** — `core/output_safety.py::sanitize_answer` strips HTML/script/event-handler from LLM output before returning
- Error responses return generic message + opaque correlation_id; KHÔNG bao giờ trả raw exception text
- CORS configured với explicit allowlist; **default empty (deny-all), not `["*"]`** (M3-sec)
- Debug session files honor `RAG_DEBUG_PERSIST` env flag
- **NEW: `RAG_LOG_REDACT_QUERIES=1`** — replaces user queries với `<redacted-{hash[:8]}>` in rag_logger output
- `legal_graph.py` moved to `experiments/legal_graph/`; **NEW: pickle.load replaced với json.load OR `__init__.py` raises ImportError unless `ENABLE_EXPERIMENTAL_LEGAL_GRAPH=1`**
- **NEW: SSE concurrency cap** — `asyncio.Semaphore(N)` (default 4) at /ask/stream entry; max_tokens cap per request
- **NEW: `/debug-files` StaticFiles mount REMOVED** — replaced with authed `@router.get("/debug/files/{name}", dependencies=[Depends(require_admin)])` returning `FileResponse`

### Non-functional
- Token compare phải dùng `hmac.compare_digest` (timing-attack safe) **+ length pre-check decoy compare** (H2-sec)
- **NEW: `HVHQ_ADMIN_TOKEN` < 32 chars at boot → service refuses to start** (defense-in-depth)
- Auth dependency reusable (1 module, không copy-paste)
- Rate limit phải work cross-worker (file-based stub trong Phase 1 với documented "workers=1 only" caveat, replace bằng SQLite trong Phase 3)
- Existing 512 tests vẫn pass sau migration (test fixture inject token)
- **NEW: Startup banner logs `[STARTUP] Admin auth: ENABLED (token len=XX)` or `DISABLED`** so operators see state

## Architecture

```
Request flow:
┌─────────────────┐
│ FastAPI Request │
└────────┬────────┘
         ▼
┌──────────────────────────────────┐
│ CORSMiddleware                   │
│ (default deny-all, env allowlist)│
└────────┬──────────────────────────┘
         ▼
┌──────────────────────────────────┐
│ Exception handlers               │
│ (correlation_id, generic msg)    │
└────────┬──────────────────────────┘
         ▼
   ┌─────┴─────┐
   ▼           ▼
┌──────────┐  ┌──────────────────────────────────┐
│ Public   │  │ Admin (router-level gate)         │
│ routes   │  │ APIRouter(dependencies=[          │
│ + rate   │  │   Depends(require_admin)          │
│ limit    │  │ ])                                │
│ + sema-  │  │                                   │
│ phore    │  │ - debug, system_config, models    │
│ (SSE)    │  │ - knowledge_base, embedding_*     │
│          │  │ - logging_metrics, analytics(C/D) │
│          │  │ - prompts (reload+set)            │
│          │  │ - api_v1 (cache.clear)            │
└──────────┘  └──────────────────────────────────┘

Public allowlist (NO auth):
  GET /, /static/*
  GET, POST /ask, /ask/stream, /ask/clear-history, /ask/intents
  GET /api/v1/health, /api/v1/health/live, /api/v1/health/ready

Drift-proof gate:
  tests/test_auth_route_enumeration.py walks app.routes at runtime;
  every route NOT in public allowlist must have require_admin in deps chain.
  CI fails if drift detected.
```

New modules:
- `core/auth.py` — `require_admin(authorization: str = Header(None))` dependency + length pre-check + boot guard
- `core/path_safety.py` — `safe_join(base, user_input) -> Path` + `safe_filename(name)` with Windows-specific guards
- `core/rate_limit.py` — file-based limiter (Phase 1 stub) **with explicit "workers=1 only" startup check**
- `core/error_handlers.py` — generic exception handlers + correlation_id (UUID4)
- `core/output_safety.py` — `sanitize_answer(text)` strips HTML/JS/event handlers before returning to client
- `core/sse_concurrency.py` — `asyncio.Semaphore(N)` cap for /ask/stream; max_tokens enforcement helper

## Related Code Files

### Create
- `core/auth.py` — admin token Bearer dependency
- `core/path_safety.py` — safe_join + safe_filename helpers
- `core/rate_limit.py` — file-based per-IP limiter (Phase 1 stub)
- `core/error_handlers.py` — `register_exception_handlers(app)` returns generic+correlation_id
- `core/output_safety.py` — `sanitize_answer(text)` for stored-XSS prevention (NEW)
- `core/sse_concurrency.py` — semaphore + max_tokens cap (NEW)
- `experiments/legal_graph/legal_graph.py` — moved
- `experiments/legal_graph/__init__.py` — **NEW: raises ImportError unless `ENABLE_EXPERIMENTAL_LEGAL_GRAPH=1`**
- `experiments/legal_graph/tests/test_legal_graph.py` — moved
- `experiments/legal_graph/README.md` — explain experimental status + pickle limitation
- `experiments/legal_graph/OWNERS.md` — **NEW: contact + sunset date**
- `.env.example` — document HVHQ_ADMIN_TOKEN, HVHQ_CORS_ORIGINS, RAG_DEBUG_PERSIST, RAG_LOG_REDACT_QUERIES, MAX_GENERATE_TOKENS_PER_REQUEST, SSE_CONCURRENCY_LIMIT, ENABLE_EXPERIMENTAL_LEGAL_GRAPH
- `scripts/generate_admin_token.py` — **NEW: `secrets.token_urlsafe(48)` printer for first-deploy bootstrap** (O1-sec)
- `docs/INSTALLATION.md` — section "First-Run Setup" with token generation step

### Test files (TDD — write FIRST)
- `tests/test_auth_dependency.py` — token validation, timing safety, missing token
- `tests/test_auth_token_edge_cases.py` — **NEW (H2-sec):** empty token, short token, lowercase bearer, tab separator, length-leak timing
- `tests/test_auth_route_enumeration.py` — **NEW (H1-sec):** walks `app.routes`, asserts every non-allowlisted mutation has `require_admin`
- `tests/test_path_safety.py` — parametrized path-traversal payloads (cross-platform)
- `tests/test_path_safety_windows.py` — **NEW (H6-sec):** NTFS ADS, CON/PRN/AUX/NUL, UNC, junctions, RTL, NFC/NFD (skip when not Windows for FS-specific)
- `tests/test_endpoint_auth_gates.py` — every mutation endpoint rejects without token (status==401, NOT 422)
- `tests/test_info_disclosure_endpoints.py` — **NEW (H4-sec):** /system/status, /api/analytics/recent, /prompts/, /config/export, /embedding/consistency/*, /performance/* — auth required OR redacted shape
- `tests/test_static_debug_files_authed.py` — **NEW (H3-sec):** /debug-files/* (no auth) → 401; /debug-files/../app_factory.py → 400
- `tests/test_error_sanitization.py` — exception handlers return generic + correlation_id
- `tests/test_cors_middleware.py` — disallowed origin rejected, allowed origin OK, **default empty deny-all**
- `tests/test_debug_pii_toggle.py` — RAG_DEBUG_PERSIST=0 no files written, in-memory traces metadata-only
- `tests/test_log_pii_redaction.py` — **NEW (H10-sec):** RAG_LOG_REDACT_QUERIES=1 redacts queries
- `tests/test_upload_security.py` — **NEW (H5-sec):** size cap before parse, MIME sniff, extension allowlist, TOCTOU symlink/junction defense
- `tests/test_legal_graph_moved.py` — verify no production import (cross-platform Python, NOT subprocess grep)
- `tests/test_legal_graph_pickle_disabled.py` — **NEW (H11-sec):** import without env flag → ImportError; with flag → pickle replaced or hardened
- `tests/test_output_xss.py` — **NEW (H9-sec):** `<script>` in document chunk → response sanitized
- `tests/test_sse_concurrency_limit.py` — **NEW (H12-sec):** N+1 SSE conns → 503; close N → CPU idle <5s
- `tests/test_prompt_injection_extended.py` — **NEW (deferred from Phase 02 H7-sec — landed in Phase 01 with prompt_safety):** chat-template tokens, Vietnamese imperatives, Unicode, RTL

### Modify
- `routes/debug.py` — `router = APIRouter(dependencies=[Depends(require_admin)])` (router-level gate); add new GET /debug/files/{name} authed
- `routes/system_config.py` — router-level auth + delete dead `api_restore_config` (208-238)
- `routes/models.py` — router-level auth + restrict model_path via `safe_join` against LLM_MODELS_DIR
- `routes/knowledge_base.py` — router-level auth + safe_join on upload/delete + tighten kb_name regex; **factor out `_save_upload_safely(upload, dest_dir)` helper shared with /upload root** (DRY, closes M5-sec)
- `routes/embedding_migration_routes.py` — router-level auth + restrict model paths (line 218-271 also vulnerable per M7-sec)
- `routes/api_v1.py` — auth dep on `/cache/clear`; **leave `/health/*` and `/metrics` public per allowlist; redact `/metrics/json` system info** (H4-sec)
- `routes/analytics.py` — **router-level auth EXCEPT GET /api/analytics/overview (redacted shape, no recent queries)**; remove `/recent` endpoint OR auth-gate it
- `routes/logging_metrics_routes.py` — router-level auth on config mutations
- `routes/ask.py` — sanitize error responses, fix `/ask/session/{id}` UUID server-generated, rate limit + semaphore deps, sanitize institution_headers via typed metadata (closes H8-sec — punt regex extraction); reduce Pydantic `AskReq.question` `max_length=2000` (CC3, single source of truth)
- `routes/ask_streaming_handler.py` — convert to async + `is_disconnected` check + semaphore + max_tokens cap; remove ad-hoc `Access-Control-Allow-Origin: *`; sanitize SSE chunk content via `output_safety.sanitize_answer`
- `routes/prompts.py` — upgrade localhost gate to admin auth (router-level); **GET /prompts/ + GET /prompts/{name} now ALSO authed** (H4-sec — leaks template content to attacker)
- `routes/system.py` — `/system/status` returns redacted shape `{ok: bool, components_loaded: bool}` for non-admin OR auth-gates entire endpoint
- `core/app_factory.py` — add `CORSMiddleware` (default deny-all), register exception handlers, **REMOVE `app.mount("/debug-files", StaticFiles(...))`** (H3-sec), add startup banner with auth state, safe upload helper integration, signature change `create_app(test_mode=False)` per Phase 00 contract
- `core/kb_manager.py` — safe_join cho kb_name → filesystem path
- `core/rag_debugger.py` — RAG_DEBUG_PERSIST env flag + session_id regex validation + retention cap; **when persist=0, in-memory `active_sessions` stores ONLY metadata (timing, counts), NOT raw query/answer/context** (H10-sec)
- `core/rag_logger.py` — validate RAG_LOG_FILE path under LOG_DIR; **add `RAG_LOG_REDACT_QUERIES` env flag → replace logged user queries with `<redacted-{hash[:8]}>`** (H10-sec)
- `core/responses.py` — `error_response_safe(...)` helper với correlation_id

### Delete (sau khi tests xanh)
- `core/legal_graph.py` (moved)
- `tests/test_legal_graph.py` (moved)
- Dead code `routes/system_config.py:208-238`
- Legacy path scan `routes/models.py:106-131` (verify trước)
- **`app.mount("/debug-files", StaticFiles(...))` line in `core/app_factory.py`** (NEW — H3-sec)

## Implementation Steps (TDD-first)

### TDD Cycle 1 — Auth dependency (REVISED)

**Test first** (`tests/test_auth_dependency.py`):
```python
class TestAuthDependency:
    def test_missing_authorization_returns_401(self, client):
        response = client.post("/debug/sessions", json={})
        assert response.status_code == 401  # NOT 422 — body validation must NOT short-circuit auth

    def test_wrong_token_returns_403(self, client, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        response = client.post("/debug/sessions", headers={"Authorization": "Bearer wrong-token-x" * 3}, json={})
        assert response.status_code == 403

    def test_correct_token_passes(self, auth_client):
        response = auth_client.post("/debug/sessions", json={})
        assert response.status_code not in (401, 403)

    def test_token_compare_uses_hmac_compare_digest(self):
        import inspect
        from core.auth import require_admin
        source = inspect.getsource(require_admin)
        assert "compare_digest" in source

    def test_no_token_env_returns_503(self, client, monkeypatch):
        monkeypatch.delenv("HVHQ_ADMIN_TOKEN", raising=False)
        response = client.post("/debug/sessions", json={})
        assert response.status_code == 503
```

### TDD Cycle 1b — Token edge cases (NEW, closes H2-sec)

**Test first** (`tests/test_auth_token_edge_cases.py`):
```python
class TestAuthTokenEdgeCases:
    def test_empty_token_env_returns_503(self, client, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "")
        response = client.post("/debug/sessions", json={})
        assert response.status_code == 503

    def test_short_token_at_boot_refuses(self, monkeypatch):
        """Tokens shorter than 32 chars must fail at startup, not at request time."""
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "short")
        from core.auth import validate_token_strength
        with pytest.raises(SystemExit):  # Or RuntimeError at app boot
            validate_token_strength()

    def test_bearer_with_tab_separator_returns_401(self, client, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        response = client.post("/debug/sessions", headers={"Authorization": "Bearer\t" + "x" * 48}, json={})
        assert response.status_code == 401

    def test_lowercase_bearer_returns_401(self, client, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        response = client.post("/debug/sessions", headers={"Authorization": "bearer " + "x" * 48}, json={})
        assert response.status_code == 401

    def test_empty_after_bearer_returns_401(self, client, monkeypatch):
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        response = client.post("/debug/sessions", headers={"Authorization": "Bearer "}, json={})
        assert response.status_code == 401  # NOT 403

    def test_length_mismatch_does_not_leak_timing(self, client, monkeypatch):
        """Time short-vs-long token attempts; difference < 1ms (decoy compare runs)."""
        import time
        monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
        timings_short, timings_long = [], []
        for _ in range(50):
            t0 = time.perf_counter_ns()
            client.post("/debug/sessions", headers={"Authorization": "Bearer y"}, json={})
            timings_short.append(time.perf_counter_ns() - t0)
            t0 = time.perf_counter_ns()
            client.post("/debug/sessions", headers={"Authorization": "Bearer " + "y" * 48}, json={})
            timings_long.append(time.perf_counter_ns() - t0)
        median_short = sorted(timings_short)[25]
        median_long = sorted(timings_long)[25]
        # < 1ms difference (1_000_000 ns)
        assert abs(median_short - median_long) < 1_000_000
```

**Implementation** (`core/auth.py`):
```python
import os
import hmac
import logging
from fastapi import Header, HTTPException
from typing import Optional

_log = logging.getLogger(__name__)
MIN_TOKEN_LEN = 32

def validate_token_strength() -> None:
    """Boot-time check. Service refuses to start if token misconfigured."""
    expected = os.getenv("HVHQ_ADMIN_TOKEN", "")
    if not expected:
        _log.warning("[STARTUP] Admin auth: DISABLED — set HVHQ_ADMIN_TOKEN to enable mutation endpoints")
        return
    if len(expected) < MIN_TOKEN_LEN:
        raise RuntimeError(
            f"HVHQ_ADMIN_TOKEN must be ≥ {MIN_TOKEN_LEN} chars (got {len(expected)}). "
            "Generate via: python scripts/generate_admin_token.py"
        )
    _log.info(f"[STARTUP] Admin auth: ENABLED (token len={len(expected)})")

def require_admin(authorization: Optional[str] = Header(None)) -> None:
    expected = os.getenv("HVHQ_ADMIN_TOKEN", "")
    if not expected:
        raise HTTPException(503, "Admin endpoints disabled (HVHQ_ADMIN_TOKEN not set)")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Authorization: Bearer <token>")
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(401, "Empty bearer token")
    # Length pre-check + decoy compare to mitigate timing attack
    if len(token) != len(expected):
        hmac.compare_digest(expected, expected)  # decoy work for constant-time
        raise HTTPException(403, "Invalid token")
    if not hmac.compare_digest(token, expected):
        raise HTTPException(403, "Invalid token")
```

Call `validate_token_strength()` from `core/app_factory.py:create_app` before middleware registration.

### TDD Cycle 2 — Path safety (REVISED + Windows-specific extension)

**Test first** (`tests/test_path_safety.py`):
```python
PATH_TRAVERSAL_PAYLOADS_CROSS_PLATFORM = [
    "../etc/passwd",
    "../../../../windows/system32/config/sam",
    "data/../models/evil.gguf",
    "kb_with_\x00_null",
    "kb-name-with-\nnewline",
    "deféault",  # NFC vs NFD collision
]

@pytest.mark.parametrize("payload", PATH_TRAVERSAL_PAYLOADS_CROSS_PLATFORM)
class TestPathSafetyCrossPlatform:
    def test_safe_join_rejects_traversal(self, tmp_path, payload):
        from core.path_safety import safe_join
        with pytest.raises(ValueError, match="(traversal|invalid|null)"):
            safe_join(tmp_path, payload)

    def test_safe_join_accepts_relative(self, tmp_path):
        from core.path_safety import safe_join
        result = safe_join(tmp_path, "subdir/file.txt")
        assert result.is_relative_to(tmp_path.resolve())

    def test_safe_filename_strips_components(self, tmp_path):
        from core.path_safety import safe_filename
        assert safe_filename("../etc/passwd") == "passwd"
        assert safe_filename("dir\\..\\..\\evil.exe") == "evil.exe"
```

**Test first** (`tests/test_path_safety_windows.py` — NEW, closes H6-sec):
```python
import sys
import pytest

WINDOWS_RESERVED = ["CON", "PRN", "AUX", "NUL", "COM1", "COM9", "LPT1", "LPT9"]
WINDOWS_FS_PAYLOADS = [
    ("default:secret", "NTFS ADS"),
    ("\\\\?\\C:\\evil", "UNC long-path"),
    ("\\\\server\\share\\file", "UNC remote"),
    ("default.", "trailing dot"),
    ("default ", "trailing space"),
    ("def‮ault.txt", "RTL override"),
    ("def​aulttxt", "ZWSP zero-width"),
    ("PROGRA~1", "8.3 short name"),
]

class TestPathSafetyWindowsAlways:
    """Cross-platform tests for Windows-specific patterns (rejection logic, no FS interaction)."""
    @pytest.mark.parametrize("name", WINDOWS_RESERVED)
    def test_safe_filename_rejects_reserved_names(self, name):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError, match="reserved"):
            safe_filename(name)
        with pytest.raises(ValueError, match="reserved"):
            safe_filename(name + ".txt")

    @pytest.mark.parametrize("payload, desc", WINDOWS_FS_PAYLOADS)
    def test_safe_filename_rejects_windows_payloads(self, payload, desc):
        from core.path_safety import safe_filename
        with pytest.raises(ValueError):
            safe_filename(payload)

    def test_safe_filename_strips_trailing_dots(self):
        from core.path_safety import safe_filename
        # "default..." should be rejected or normalized
        with pytest.raises(ValueError):
            safe_filename("default...")

    def test_safe_filename_normalizes_nfc(self):
        from core.path_safety import safe_filename
        # NFD form: e + combining acute accent
        nfd_name = "café.txt"
        result = safe_filename(nfd_name)
        # After NFC normalize: é (single codepoint)
        assert "́" not in result

@pytest.mark.windows_only
@pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific FS tests")
class TestPathSafetyWindowsFS:
    def test_safe_join_detects_junction_breakout(self, tmp_path):
        """Pre-create junction at tmp_path/data/default → C:\\Windows\\System32; reject."""
        # Requires admin or `mklink /J` setup; skip if junction creation fails
        ...

    def test_safe_join_rejects_unc_root(self, tmp_path):
        from core.path_safety import safe_join
        with pytest.raises(ValueError, match="UNC"):
            safe_join(tmp_path, "\\\\server\\share")
```

**Implementation** (`core/path_safety.py`):
```python
import os
import re
import unicodedata
from pathlib import Path

WINDOWS_RESERVED_RE = re.compile(r"^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(\.|$)", re.IGNORECASE)
ZERO_WIDTH_RE = re.compile(r"[​-‍⁠﻿‪-‮]")
SAFE_FILENAME_RE = re.compile(r"^[a-zA-Z0-9._-]{1,200}$")

def safe_filename(name: str) -> str:
    if not name or not isinstance(name, str):
        raise ValueError("Empty or non-string filename")
    name = unicodedata.normalize("NFC", name)
    if "\x00" in name:
        raise ValueError("Null byte in filename")
    if ZERO_WIDTH_RE.search(name):
        raise ValueError("Zero-width or directional override character in filename")
    # Strip path components
    name = os.path.basename(name.replace("\\", "/"))
    # Trailing dots/spaces (Windows trims)
    if name != name.rstrip(". "):
        raise ValueError("Filename has trailing dot or space (Windows-incompatible)")
    if WINDOWS_RESERVED_RE.match(name):
        raise ValueError(f"Reserved Windows filename: {name}")
    if ":" in name:  # NTFS ADS
        raise ValueError("Colon in filename (NTFS ADS)")
    if not SAFE_FILENAME_RE.match(name):
        raise ValueError(f"Filename contains forbidden characters: {name!r}")
    return name

def safe_join(base: Path, user_input: str) -> Path:
    base = Path(base).resolve()
    if user_input.startswith("\\\\") or user_input.startswith("//"):
        raise ValueError("UNC paths not allowed")
    user_input = unicodedata.normalize("NFC", user_input)
    if "\x00" in user_input or ZERO_WIDTH_RE.search(user_input):
        raise ValueError("Null/zero-width character in path")
    candidate = (base / user_input).resolve()
    if not candidate.is_relative_to(base):
        raise ValueError(f"Path traversal detected: {user_input}")
    # Junction/symlink defense: realpath comparison
    real = Path(os.path.realpath(candidate))
    if not real.is_relative_to(base):
        raise ValueError(f"Junction/symlink escape detected: {user_input}")
    return candidate
```

### TDD Cycle 3 — Drift-proof endpoint auth gates (REVISED, closes H1-sec)

**Test first** (`tests/test_auth_route_enumeration.py` — NEW):
```python
class TestAuthRouteEnumeration:
    """Drift-proof: walks app.routes at runtime; every non-allowlisted mutation must have require_admin."""

    PUBLIC_ALLOWLIST = {
        ("GET", "/"),
        ("GET", "/static/{path:path}"),
        ("GET", "/api/v1/health"),
        ("GET", "/api/v1/health/live"),
        ("GET", "/api/v1/health/ready"),
        ("POST", "/ask"),
        ("POST", "/ask/stream"),
        ("POST", "/ask/clear-history"),
        ("GET", "/ask/intents"),
        ("POST", "/ask/classify"),
        # Read-only that are intentionally public (verify each is safe per H4):
        ("GET", "/api/analytics/overview"),  # redacted shape
    }

    MUTATION_METHODS = {"POST", "PUT", "DELETE", "PATCH"}

    def test_every_non_allowlisted_route_has_require_admin(self, client):
        from core.auth import require_admin
        from core.app_factory import create_app
        app = create_app(test_mode=True)
        violations = []
        for route in app.routes:
            if not hasattr(route, "methods") or not hasattr(route, "path"):
                continue
            for method in route.methods:
                key = (method, route.path)
                if key in self.PUBLIC_ALLOWLIST:
                    continue
                # Walk dependency chain
                deps = getattr(route, "dependencies", []) + getattr(route, "dependant", None) and route.dependant.dependencies or []
                has_admin = any(
                    getattr(d, "call", None) is require_admin or
                    (hasattr(d, "dependant") and any(getattr(sub, "call", None) is require_admin for sub in (d.dependant.dependencies if d.dependant else [])))
                    for d in deps
                )
                if not has_admin:
                    violations.append(f"{method} {route.path}")
        assert not violations, (
            "Routes missing require_admin (and not in allowlist):\n" + "\n".join(violations) +
            "\nEither apply Depends(require_admin) or add to PUBLIC_ALLOWLIST with justification."
        )

    def test_allowlist_routes_actually_exist(self, client):
        """Drift check reverse: allowlisted routes must exist in app — no stale entries."""
        from core.app_factory import create_app
        app = create_app(test_mode=True)
        actual = {(m, r.path) for r in app.routes for m in (getattr(r, "methods", set()) or set())}
        for entry in self.PUBLIC_ALLOWLIST:
            assert entry in actual, f"Allowlist entry {entry} no longer in app.routes (route renamed/deleted?)"
```

**Test first** (`tests/test_endpoint_auth_gates.py` — strict 401):
```python
MUTATION_ENDPOINTS = [...]  # As before but extended

@pytest.mark.parametrize("method,path", MUTATION_ENDPOINTS)
class TestAuthGate:
    def test_endpoint_returns_401_without_auth(self, client, method, path):
        """Strict 401 — NOT 422 (body validation short-circuit) or 403 (auth ran but rejected)."""
        response = client.request(method, path, json={})
        assert response.status_code == 401, (
            f"{method} {path} returned {response.status_code} without auth. "
            f"422 means body validation ran before auth — Depends order wrong. "
            f"403 means auth ran — but no token was given, so 401 is correct."
        )
```

**Implementation:** Each `routes/*.py` admin module changes from `router = APIRouter(...)` to:
```python
from core.auth import require_admin
router = APIRouter(prefix=..., tags=..., dependencies=[Depends(require_admin)])
```
This applies to ALL endpoints in the router. Public routes (`/api/v1/health/*`) explicitly opt-out via `dependencies=[]` in their decorator (visible in code review).

### TDD Cycle 4 — Info-disclosure gating (NEW, closes H4-sec)

**Test first** (`tests/test_info_disclosure_endpoints.py` — NEW):
```python
INFO_DISCLOSURE_ENDPOINTS = [
    "/system/status",
    "/prompts/",
    "/prompts/legal",
    "/config/export",
    "/config/backup",
    "/api/analytics/recent",
    "/api/analytics/popular-words",
    "/api/analytics/timeseries",
    "/api/v1/metrics",
    "/api/v1/metrics/json",
    "/embedding/consistency/check-all",
    "/embedding/models/compare",
    "/migration/status",
    "/performance/models",
    "/debug/files",
    "/debug/sessions",
]

@pytest.mark.parametrize("path", INFO_DISCLOSURE_ENDPOINTS)
class TestInfoDisclosure:
    def test_requires_auth_or_returns_redacted(self, client, path):
        """Either 401 OR returns shape with NO sensitive fields."""
        response = client.get(path)
        if response.status_code == 401:
            return  # Auth-gated — OK
        assert response.status_code in (200, 503)
        body = response.text
        # Sensitive markers must NOT be present in unauthed response
        assert "/home/" not in body and "C:\\" not in body and "data/" not in body
        assert ".gguf" not in body
        assert "session_id" not in body or "***" in body
```

**Implementation:** Apply router-level `dependencies=[Depends(require_admin)]` to:
- `routes/system_config.py` (already gates POST mutations; ALSO gate GET /config/export, /config/backup)
- `routes/prompts.py` (ALL GETs leak template content per H4)
- `routes/embedding_migration_routes.py` (ALL GETs)
- `routes/analytics.py` (gate /recent, /popular-words, /timeseries; leave /overview public with redacted shape — strip `recent_queries` field)
- `routes/api_v1.py` /metrics: redact process info (CPU/mem stay, custom counters stay; remove env/config dump)
- `routes/system.py` `/system/status`: return `{ok: bool, components_loaded: bool, debug_enabled: false}` for unauthed; full shape for authed

### TDD Cycle 5 — `/debug-files` static mount removal (NEW, closes H3-sec)

**Test first** (`tests/test_static_debug_files_authed.py` — NEW):
```python
class TestDebugFilesAuthed:
    def test_legacy_static_mount_removed(self, client):
        """Old /debug-files/* path must NOT serve static files."""
        response = client.get("/debug-files/anything.json")
        assert response.status_code in (401, 404)  # 404 if route gone, 401 if replaced with authed route

    def test_new_authed_route_requires_auth(self, client):
        response = client.get("/debug/files/anything.json")
        assert response.status_code == 401

    def test_authed_user_can_get_existing_file(self, auth_client, tmp_path):
        # Setup: place valid JSON in debug dir, request via authed route, assert 200
        ...

    def test_traversal_in_authed_route_rejected(self, auth_client):
        response = auth_client.get("/debug/files/..%2Fapp_factory.py")
        assert response.status_code in (400, 404)
```

**Implementation:**
1. Remove `app.mount("/debug-files", StaticFiles(directory=DEBUG_DIR), name="debug-files")` from `core/app_factory.py`
2. Add to `routes/debug.py`:
```python
from fastapi import Depends
from fastapi.responses import FileResponse
from core.auth import require_admin
from core.path_safety import safe_join

@router.get("/files/{filename}", dependencies=[Depends(require_admin)])
def serve_debug_file(filename: str):
    safe_path = safe_join(DEBUG_DIR, filename)
    if not safe_path.exists() or not safe_path.is_file():
        raise HTTPException(404)
    return FileResponse(safe_path, media_type="application/json")
```
3. Update `routes/debug.py:49` `api_list_debug_files` so returned `url` field points to `/debug/files/{name}` (new authed path)

### TDD Cycle 6 — Error sanitization (UNCHANGED from original)

(As original — Cycle 4)

### TDD Cycle 7 — Path-safe upload with hardening (REVISED, closes H5-sec)

**Test first** (`tests/test_upload_security.py` — NEW + extends original):
```python
class TestUploadSecurity:
    def test_extension_allowlist(self, auth_client):
        files = {"file": ("evil.exe", b"MZ\x90\x00", "application/octet-stream")}
        response = auth_client.post("/upload", files=files)
        assert response.status_code == 400

    def test_size_cap_before_full_read(self, auth_client):
        """50MB+ rejected via Content-Length, not after streaming whole body."""
        # Send Content-Length: 100MB, expect 413 before full upload
        ...

    def test_mime_sniff_rejects_disguised_binary(self, auth_client):
        """Content-Type: text/plain claimed, but bytes are PE/ELF — reject."""
        files = {"file": ("doc.txt", b"MZ\x90\x00" + b"x" * 100, "text/plain")}
        response = auth_client.post("/upload", files=files)
        assert response.status_code == 400

    def test_toctou_symlink_dest_rejected(self, auth_client, tmp_path, monkeypatch):
        """Pre-create symlink at dest path; upload must fail-atomic."""
        import os
        monkeypatch.setenv("DATA_DIR", str(tmp_path))
        target = tmp_path / "evil.txt"
        target.symlink_to("/etc/passwd")  # Linux; Windows: junction
        files = {"file": ("evil.txt", b"data", "text/plain")}
        response = auth_client.post("/upload", files=files)
        assert response.status_code in (400, 409)
        assert target.is_symlink()  # Symlink not overwritten

    def test_traversal_filename_rejected(self, auth_client):
        files = {"file": ("../etc/passwd", b"data", "text/plain")}
        response = auth_client.post("/upload", files=files)
        assert response.status_code == 400

    def test_root_upload_and_kb_upload_share_helper(self):
        """DRY check: both endpoints call same _save_upload_safely helper."""
        import inspect
        from core.app_factory import upload_handler  # or similar
        from routes.knowledge_base import upload_to_kb
        # Both should reference _save_upload_safely
        assert "_save_upload_safely" in inspect.getsource(upload_handler) or "_save_upload" in inspect.getsource(upload_handler)
```

**Implementation:** Extract shared helper to `core/path_safety.py` or new `core/upload_safety.py`:
```python
import os
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50MB

def _save_upload_safely(upload, dest_dir: Path) -> Path:
    # Pre-parse Content-Length check
    content_length = int(upload.headers.get("content-length", 0))
    if content_length > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large")
    # Filename validation
    name = safe_filename(upload.filename or "")
    if Path(name).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"Extension not allowed (allowed: {ALLOWED_EXTENSIONS})")
    dest = safe_join(dest_dir, name)
    # TOCTOU-safe atomic create
    fd = os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            written = 0
            while chunk := upload.file.read(64 * 1024):
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "File exceeds size cap during read")
                # Optional: MIME sniff first 512 bytes via libmagic (best-effort)
                f.write(chunk)
    except FileExistsError:
        raise HTTPException(409, "File exists at destination (refusing to overwrite)")
    return dest
```

### TDD Cycle 8 — CORS middleware (REVISED, closes M3-sec)

**Test first** (`tests/test_cors_middleware.py`):
```python
class TestCORS:
    def test_default_no_env_denies_all(self, client, monkeypatch):
        monkeypatch.delenv("HVHQ_CORS_ORIGINS", raising=False)
        # NO Access-Control-Allow-Origin header on cross-origin request
        response = client.options("/ask", headers={"Origin": "https://anywhere.com", "Access-Control-Request-Method": "POST"})
        assert "access-control-allow-origin" not in response.headers

    def test_explicit_origin_allowed(self, client, monkeypatch):
        monkeypatch.setenv("HVHQ_CORS_ORIGINS", "http://internal.hvhq.local")
        # Force re-create app with new env
        ...

    def test_no_wildcard_in_streaming_response(self, auth_client):
        response = auth_client.post("/ask/stream", json={"question": "test", "kb": "default"})
        assert response.headers.get("access-control-allow-origin") != "*"

    def test_startup_logs_warning_when_cors_unset(self, caplog, monkeypatch):
        monkeypatch.delenv("HVHQ_CORS_ORIGINS", raising=False)
        from core.app_factory import create_app
        create_app(test_mode=True)
        assert any("CORS" in r.message for r in caplog.records)
```

### TDD Cycle 9 — Debug PII toggle (REVISED, closes H10-sec)

**Test first** (`tests/test_debug_pii_toggle.py` + new `tests/test_log_pii_redaction.py`):
```python
class TestDebugPersistToggle:
    def test_persist_off_no_files_written(self, tmp_path, monkeypatch):
        monkeypatch.setenv("RAG_DEBUG_PERSIST", "0")
        monkeypatch.setenv("RAG_DEBUG_DIR", str(tmp_path))
        from core.rag_debugger import RAGDebugger
        dbg = RAGDebugger()
        sid = dbg.start_session("test_sid_123")
        dbg.breakpoint("step1", session_id=sid, query="secret-medical-info")
        dbg.end_session(sid)
        assert len(list(tmp_path.glob("*.json"))) == 0

    def test_persist_off_in_memory_metadata_only(self, tmp_path, monkeypatch):
        """When persist=0, in-memory active_sessions stores metadata only — NOT raw query."""
        monkeypatch.setenv("RAG_DEBUG_PERSIST", "0")
        from core.rag_debugger import RAGDebugger
        dbg = RAGDebugger()
        sid = dbg.start_session("test_sid_123")
        dbg.breakpoint("step1", session_id=sid, query="secret-medical-info")
        traces = dbg.active_sessions[sid].traces
        for trace in traces:
            assert "secret-medical-info" not in str(trace.variables)
            # Metadata kept: timing, counts, step name
            assert trace.execution_time is not None

    def test_session_id_regex_validation_rejects_traversal(self):
        from core.rag_debugger import RAGDebugger
        dbg = RAGDebugger()
        with pytest.raises(ValueError):
            dbg.start_session("../../etc/passwd")

class TestLogPIIRedaction:
    def test_log_redact_queries_replaces_with_hash(self, tmp_path, monkeypatch):
        monkeypatch.setenv("RAG_LOG_REDACT_QUERIES", "1")
        monkeypatch.setenv("RAG_LOG_FILE", str(tmp_path / "rag.log"))
        from core.rag_logger import RAGLogger
        logger = RAGLogger("test")
        logger.info("ASK", "Question received: secret-patient-data")
        log_text = (tmp_path / "rag.log").read_text(encoding="utf-8")
        assert "secret-patient-data" not in log_text
        assert "<redacted-" in log_text

    def test_log_redact_off_default_logs_query(self, tmp_path, monkeypatch):
        monkeypatch.setenv("RAG_LOG_REDACT_QUERIES", "0")
        monkeypatch.setenv("RAG_LOG_FILE", str(tmp_path / "rag.log"))
        from core.rag_logger import RAGLogger
        logger = RAGLogger("test")
        logger.info("ASK", "Question received: visible-data")
        log_text = (tmp_path / "rag.log").read_text(encoding="utf-8")
        assert "visible-data" in log_text
```

### TDD Cycle 10 — Output sanitization (NEW, closes H9-sec)

**Test first** (`tests/test_output_xss.py` — NEW):
```python
class TestOutputXSS:
    def test_script_tag_in_doc_chunk_sanitized_in_response(self, auth_client, sample_kb_with_xss_doc):
        """Document contains <script>; query reranks it; response.answer must NOT contain <script."""
        response = auth_client.post("/ask", json={"question": "test query", "kb": "xss"})
        body = response.json()["answer"]
        assert "<script" not in body.lower()
        assert "javascript:" not in body.lower()
        assert "onerror=" not in body.lower()

    def test_iframe_stripped(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer("Hello <iframe src='evil'></iframe> world")
        assert "<iframe" not in result.lower()

    def test_event_handlers_stripped(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer('<p onclick="evil()">text</p>')
        assert "onclick" not in result

    def test_allowlist_tags_preserved(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer("<b>bold</b> and <i>italic</i>")
        assert "<b>" in result and "<i>" in result

    def test_sse_chunks_sanitized(self, auth_client):
        """SSE chunks must also be sanitized — XSS through streaming branch."""
        ...
```

**Implementation** (`core/output_safety.py`):
```python
import re
import bleach  # OR custom impl if no new deps

ALLOWED_TAGS = ["b", "i", "u", "ul", "ol", "li", "p", "code", "pre", "br", "strong", "em"]
ALLOWED_ATTRS = {}

def sanitize_answer(text: str) -> str:
    """Strip HTML/JS/event handlers; keep allowed semantic tags."""
    if not text:
        return text
    # If bleach unavailable, use regex fallback (less robust)
    return bleach.clean(text, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, strip=True)
```

If `bleach` not in dependencies, use fallback regex:
```python
def sanitize_answer(text: str) -> str:
    if not text:
        return text
    text = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<iframe\b[^>]*>.*?</iframe>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<style\b[^>]*>.*?</style>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"\son\w+\s*=\s*['\"][^'\"]*['\"]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"javascript:", "", text, flags=re.IGNORECASE)
    return text
```

Apply at exit point: `routes/ask.py` final answer return + `routes/ask_streaming_handler.py` per-chunk emission.

### TDD Cycle 11 — Pickle disable in experiments (NEW, closes H11-sec)

**Test first** (`tests/test_legal_graph_pickle_disabled.py` — NEW):
```python
class TestLegalGraphPickleDisabled:
    def test_import_without_env_flag_raises(self, monkeypatch):
        monkeypatch.delenv("ENABLE_EXPERIMENTAL_LEGAL_GRAPH", raising=False)
        # Force re-import
        import sys
        for mod in list(sys.modules):
            if "experiments.legal_graph" in mod:
                del sys.modules[mod]
        with pytest.raises(ImportError, match="experimental"):
            from experiments.legal_graph import legal_graph  # noqa

    def test_import_with_flag_succeeds(self, monkeypatch):
        monkeypatch.setenv("ENABLE_EXPERIMENTAL_LEGAL_GRAPH", "1")
        import sys
        for mod in list(sys.modules):
            if "experiments.legal_graph" in mod:
                del sys.modules[mod]
        from experiments.legal_graph import legal_graph
        assert legal_graph is not None

    def test_pickle_load_replaced_with_json_or_disabled(self, monkeypatch):
        """Either pickle.load is gone (replaced with json), or wrapped with safe_loads."""
        from pathlib import Path
        source = Path("experiments/legal_graph/legal_graph.py").read_text(encoding="utf-8")
        # Either no pickle.load, or comment explaining safety wrapper
        assert "pickle.load" not in source or "# SAFETY:" in source
```

**Implementation** (`experiments/legal_graph/__init__.py`):
```python
import os
if os.getenv("ENABLE_EXPERIMENTAL_LEGAL_GRAPH") != "1":
    raise ImportError(
        "experiments.legal_graph is experimental and disabled by default. "
        "Set ENABLE_EXPERIMENTAL_LEGAL_GRAPH=1 to enable. "
        "WARNING: this module loads pickle files which can execute arbitrary code; "
        "do not enable in production with untrusted KB data."
    )
```

Replace `pickle.load(f)` with `json.load(f)` in `legal_graph.py` (1-line if data structure permits) OR wrap with explicit threat-model warning comment. Update `tests/test_legal_graph_moved.py` to use cross-platform Python path checks (NO `subprocess.run(["grep", ...])` — Windows incompat per H11):

```python
def test_no_production_import_of_legal_graph():
    from pathlib import Path
    import re
    pattern = re.compile(r"from\s+core\.legal_graph|import\s+core\.legal_graph")
    matches = []
    for p in Path("core").rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        if pattern.search(text):
            matches.append(str(p))
    for p in Path("routes").rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        if pattern.search(text):
            matches.append(str(p))
    assert not matches, f"Production code imports core.legal_graph: {matches}"
```

### TDD Cycle 12 — SSE concurrency cap (NEW, closes H12-sec)

**Test first** (`tests/test_sse_concurrency_limit.py` — NEW):
```python
import asyncio
import httpx
import pytest

class TestSSEConcurrencyLimit:
    @pytest.mark.asyncio
    async def test_n_plus_1_concurrent_returns_503(self, monkeypatch):
        monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "2")
        from core.app_factory import create_app
        app = create_app(test_mode=True)
        async with httpx.AsyncClient(app=app, base_url="http://test") as ac:
            # Open 2 concurrent (within limit)
            tasks = [ac.stream("POST", "/ask/stream", json={"question": f"q{i}", "kb": "default"}) for i in range(2)]
            # 3rd request → 503
            extra = await ac.post("/ask/stream", json={"question": "q3", "kb": "default"})
            assert extra.status_code == 503

    @pytest.mark.asyncio
    async def test_max_tokens_enforced(self, monkeypatch, mock_llm):
        monkeypatch.setenv("MAX_GENERATE_TOKENS_PER_REQUEST", "10")
        ...

    @pytest.mark.asyncio
    async def test_disconnect_drops_within_5s(self, mock_llm):
        """Open SSE conn, close immediately, server CPU back to idle in <5s."""
        ...
```

**Implementation** (`core/sse_concurrency.py`):
```python
import asyncio
import os
from fastapi import HTTPException

_SEMAPHORE = None

def get_sse_semaphore() -> asyncio.Semaphore:
    global _SEMAPHORE
    if _SEMAPHORE is None:
        limit = int(os.getenv("SSE_CONCURRENCY_LIMIT", "4"))
        _SEMAPHORE = asyncio.Semaphore(limit)
    return _SEMAPHORE

async def acquire_sse_slot():
    sem = get_sse_semaphore()
    if sem.locked() and sem._value <= 0:
        raise HTTPException(503, "Server busy — too many concurrent streams")
    await sem.acquire()

def get_max_tokens() -> int:
    return int(os.getenv("MAX_GENERATE_TOKENS_PER_REQUEST", "512"))
```

Wrap `/ask/stream` handler with `async with semaphore:` guard. Pass `get_max_tokens()` to `llama_cpp.create_completion(max_tokens=...)`.

### TDD Cycles 13-14 — Existing original cycles (UNCHANGED)
- Cycle 13: Restrict model_path to LLM_MODELS_DIR/EMBEDDING_MODELS_DIR (also covers `embedding_migration_routes.py:218`, M7-sec)
- Cycle 14: `/ask/session/{id}` UUID server-generated; reject client-supplied non-UUID-v4 (M5-sec)

## Implementation Order (REVISED)

1. **Cycle 1**: `core/auth.py` (with token boot guard + length check)
2. **Cycle 1b**: Token edge cases
3. **Cycle 2**: `core/path_safety.py` cross-platform + Windows
4. **Cycle 3**: Drift-proof auth via route enumeration + router-level `dependencies=[Depends(require_admin)]`
5. **Cycle 4**: Info-disclosure gating
6. **Cycle 5**: Drop `/debug-files` static mount → authed FileResponse
7. **Cycle 6**: Error sanitization + correlation_id
8. **Cycle 7**: `/upload` hardening (size, MIME, TOCTOU, allowlist)
9. **Cycle 8**: CORS deny-by-default
10. **Cycle 9**: Debug PII toggle + log redaction
11. **Cycle 10**: Output XSS sanitization
12. **Cycle 11**: Pickle disable in experiments + cross-platform legal_graph_moved test
13. **Cycle 12**: SSE concurrency cap + max_tokens
14. **Cycle 13**: Model path restriction
15. **Cycle 14**: `/ask/session/{id}` UUID server-generated
16. **Cleanup**: Delete dead code, move legal_graph
17. **Update docs**: `.env.example`, `docs/INSTALLATION.md` "First-Run Setup", `docs/API_REFERENCE.md` Authorization header pattern, `scripts/generate_admin_token.py`

## Todo List

- [x] TDD Cycle 1: Auth dependency + token boot guard
- [x] TDD Cycle 1b: Token edge cases (length leak, lowercase bearer, etc.)
- [x] TDD Cycle 2: Path safety helper (cross-platform + Windows-specific)
- [x] TDD Cycle 3: Drift-proof router-level auth + route enumeration test
- [x] TDD Cycle 4: Info-disclosure gating (system/status, prompts/, analytics, etc.)
- [x] TDD Cycle 5: Drop /debug-files static mount → authed FileResponse
- [x] TDD Cycle 6: Error sanitization + correlation_id
- [x] TDD Cycle 7: /upload hardening (size, MIME, TOCTOU, allowlist)
- [x] TDD Cycle 8: CORS deny-by-default
- [x] TDD Cycle 9: Debug PII toggle + log redaction + in-memory metadata-only mode
- [x] TDD Cycle 10: Output XSS sanitization (HTML strip + wired into ask routes)
- [x] TDD Cycle 11: Pickle disable in experiments + cross-platform legal_graph_moved test
- [x] TDD Cycle 12: SSE concurrency cap + max_tokens enforcement
- [x] TDD Cycle 13: Model path restriction (models.py + embedding_migration_routes.py)
- [x] TDD Cycle 14: /ask/session/{id} UUID server-generated
- [x] Delete dead code (system_config:/config/restore stub, models.py legacy models/ scan)
- [x] Move legal_graph → experiments/, replace pickle.load wrapping with `# SAFETY:` annotation
- [x] Update .env.example, docs/INSTALLATION.md §3.3, scripts/generate-admin-token.py

## Success Criteria

- [ ] All Phase 01 test files PASS (16 test files)
- [ ] `pytest tests/ -v` (full suite) PASS — no regressions
- [ ] `tests/test_auth_route_enumeration.py` PASS — every non-allowlisted mutation has require_admin (drift-proof)
- [ ] Manual: `curl -X POST http://localhost:8000/models/change` returns 401
- [ ] Manual: `curl http://localhost:8000/system/status` (no auth) returns redacted shape (no /home, no .gguf, no debug_enabled)
- [ ] Manual: `curl http://localhost:8000/api/analytics/recent` (no auth) returns 401
- [ ] Manual: `curl -X POST http://localhost:8000/upload -F file=@evil.exe` returns 400
- [ ] Manual: `curl http://localhost:8000/debug-files/anything` returns 404 (mount removed)
- [ ] Manual: `curl http://localhost:8000/debug/files/test.json` returns 401
- [ ] `RAG_DEBUG_PERSIST=0 python index_and_run.py` → no files in `debug/` after requests; in-memory traces have NO raw query
- [ ] `RAG_LOG_REDACT_QUERIES=1` → log file has `<redacted-...>` instead of user queries
- [ ] `grep -r "from core.legal_graph" core/ routes/ pipelines/ index_and_run.py` → 0 matches (verified via Python AST scan, not subprocess)
- [ ] `python -c "from experiments.legal_graph import legal_graph"` → ImportError without env flag
- [ ] `HVHQ_ADMIN_TOKEN="short"` boot → service refuses to start
- [ ] `HVHQ_ADMIN_TOKEN=""` boot → service starts with admin DISABLED warning
- [ ] No `error_response(ErrorCode.INTERNAL_ERROR, str(e))` patterns left in `routes/`
- [ ] `<script>` injected in document chunk → response.answer does NOT contain `<script` (output sanitization)
- [ ] SSE: open 5 connections (limit=4) → 5th returns 503
- [ ] Web UI smoke test: `/ask` flow works (no auth needed for read-only public endpoints)

## Risk Assessment

- **Risk:** Auth gate breaks operator workflows
  - **Mitigation:** Migration note in changelog. `.env.example` includes `HVHQ_ADMIN_TOKEN`. Document Bearer pattern trong `docs/API_REFERENCE.md`. Generate-token script at `scripts/generate_admin_token.py`.
- **Risk:** Path safety changes break legitimate KB names with hyphens
  - **Mitigation:** regex `^[a-z0-9_-]{1,64}$` accepts hyphens. Test với existing KB names trước deploy.
- **Risk:** CORS deny-by-default locks out frontend
  - **Mitigation:** `.env.example` shows `HVHQ_CORS_ORIGINS=http://localhost:8000` for local dev. Startup logs WARN when unset. Operators must set explicitly.
- **Risk:** Existing 512 tests fail vì không có auth header
  - **Mitigation:** `auth_client` fixture từ Phase 00 inject Bearer header. Migration: search for tests calling mutation endpoints, swap `client` → `auth_client`.
- **Risk:** Output sanitization (bleach) adds new dependency
  - **Mitigation:** Use regex fallback if bleach unavailable. Document trade-off in `docs/CHANGELOG.md`.
- **Risk:** SSE semaphore limit too low → users get spurious 503
  - **Mitigation:** Default `SSE_CONCURRENCY_LIMIT=4` for HVHQ ~50 active users / 8 concurrent. Operators tune via env. Document target QPS in `docs/INSTALLATION.md`.
- **Risk:** TOCTOU O_EXCL incompatible with Windows
  - **Mitigation:** Python `os.open(path, O_CREAT|O_EXCL)` works on Windows but error code may differ. Test on Windows specifically.
- **Risk:** experiments/legal_graph ImportError breaks researcher workflow
  - **Mitigation:** Document in `experiments/legal_graph/README.md`: "Set ENABLE_EXPERIMENTAL_LEGAL_GRAPH=1 to use; pickle deserialization is unsafe with untrusted data."

## Security Considerations

- Token compare: `hmac.compare_digest` with length pre-check + decoy compare — verified by inspection test + timing test
- HTTPS không enforced trong app — assume reverse proxy (nginx) terminates TLS in production. **NEW: document explicit warning** if HVHQ deploys without nginx — token sniffable on LAN.
- Admin token stored in `.env` — verify `.env` trong `.gitignore`. **NEW: rotation procedure** — support comma-separated `HVHQ_ADMIN_TOKEN=tok1,tok2` for grace-period rotation (M2-sec, OPTIONAL post-Phase-01).
- Log full exception text → file qua `rag_logger`, never to client response
- Correlation ID format: `urn:uuid:{uuid4()}` — opaque, no info leak
- **NEW:** First-deploy setup documented in `docs/INSTALLATION.md` with `scripts/generate_admin_token.py`
- **NEW:** Output sanitization at exit point (defense-in-depth — frontend should also DOMPurify)
- **NEW:** SSE concurrency cap prevents llama-cpp DoS via connection flood
- **NEW:** experiments/legal_graph gated by env flag; pickle.load explicitly noted as untrusted-data hazard

## Next Steps

Sau khi Phase 01 merges:
- Phase 02: RAG correctness bugs + prompt injection (some prompt injection coverage already landed in Phase 01 Cycle 12; remaining doc-content sanitization in Phase 02)
- Phase 03: SQLite shared store migration — replaces file-based `core/rate_limit.py` stub
- Phase 04 / Phase 05: refactor + answer patches
