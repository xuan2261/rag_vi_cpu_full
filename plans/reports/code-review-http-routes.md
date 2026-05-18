# HTTP Routes Review

Scope: routes/ + core/app_factory.py + core/responses.py + core/health.py
Reviewer: code-reviewer subagent (parallel audit, 2026-05-18)

## Critical (security/correctness — must fix before merge)

### C1. Path traversal — `DELETE /kbs/{kb_name}/documents`
- File: `routes/knowledge_base.py:322-350`
- Evidence:
  ```
  full_path = Path(file_path)
  ...
  kb_data_dir = DATA_DIR / (kb_name if kb_name != "default" else "")
  if not str(full_path).startswith(str(kb_data_dir)):
  ```
- Impact: attacker-controlled `file_path` query param + flawed `startswith()` check. (a) When `kb_name=="default"`, `kb_data_dir == DATA_DIR` so ANY file inside DATA_DIR is deletable. (b) `startswith()` does not resolve symlinks or `..` — `data/kb_a/../kb_b/secret.txt` may pass. (c) No `Path.resolve()` + `is_relative_to()` check. Arbitrary file deletion.
- Fix: `full_path = (kb_data_dir / file_path).resolve(); if not full_path.is_relative_to(kb_data_dir.resolve()): reject`. Accept only filename, not absolute path. Severity: **Critical**.

### C2. Path traversal — `POST /upload` (root) and `POST /kbs/{kb_name}/upload`
- Files: `core/app_factory.py:79-86`, `routes/knowledge_base.py:353-400`
- Evidence (`app_factory.py:82-85`):
  ```
  filename = file.filename or "uploaded_file"
  dest = data_dir / filename
  with open(dest, "wb") as f: f.write(file.file.read())
  ```
- `file.filename` is attacker-controlled — values like `../../etc/passwd` or `C:\windows\temp\evil.dll` write outside `data_dir`. Same flaw in KB upload (`filename = file.filename or "uploaded_file"; file_path = upload_dir / filename`).
- Also: `file.file.read()` loads the entire upload into memory — DoS vector (no size limit). No content-type allowlist; any `.exe/.so/.py/.bat` accepted.
- Fix: `Path(file.filename).name` only, allowlist extensions, stream to disk with size cap, resolve+check parent. Severity: **Critical**.

### C3. Arbitrary model path load — `POST /models/change`, `POST /embedding/models/validate`
- Files: `routes/models.py:145-201`, `routes/embedding_migration_routes.py:218-294`
- Evidence (`models.py:159,165`):
  ```
  if not Path(req.model_path).exists(): ...
  load_llm(req.model_path)
  ```
- No restriction to `LLM_MODELS_DIR`/`EMBEDDING_MODELS_DIR`. Caller can pass `/etc/passwd`, `C:\Users\.\NTUSER.DAT`, network paths, or any GGUF file on disk. Embedding loader will execute `transformers` code from arbitrary directories (pickle/safetensors deserialization risk + RCE via `__init__.py` in custom-code models).
- Pair with C2 (upload arbitrary file) → upload malicious model → load → RCE.
- Fix: validate `Path(req.model_path).resolve().is_relative_to(LLM_MODELS_DIR.resolve())`; reject anything else. Severity: **Critical**.

### C4. No authentication / authorization on admin endpoints
- Files: many. Examples:
  - `routes/debug.py:180-200` `DELETE /debug/sessions` (clears all debug data + deletes files)
  - `routes/debug.py:289-303` `POST /debug/config` (mutates config)
  - `routes/system_config.py:31-55,96-116,147-170,208-238` `POST /config`, `POST /config/reset`, `POST /config/import`, `POST /config/restore`
  - `routes/models.py:145-201,216-239` `POST /models/change`, `POST /config/models`
  - `routes/knowledge_base.py:124-174,158-174,322-400` create/delete KB, upload, delete documents
  - `routes/embedding_migration_routes.py:90-150` `POST /embedding/consistency/fix-all` (rebuilds all indexes)
  - `routes/api_v1.py:507-530` `POST /api/v1/cache/clear`
  - `routes/logging_metrics_routes.py:31-93` config/metrics mutation
  - `routes/analytics.py:282-287` `DELETE /api/analytics/clear`
- Evidence: routers attach no auth dependency; only `routes/prompts.py:20-33` has any host check (and only on `/prompts/reload`).
- Impact: anyone reachable to the port can delete KBs, swap models to attacker-controlled path (→ C3 RCE), import arbitrary config, wipe analytics, scrape conversation/debug history, exhaust CPU by triggering full reindex. CLAUDE.md says HVHQ (internal) — but "internal" ≠ "trusted everyone on LAN".
- Fix: bind admin endpoints behind auth (token or localhost gate like `_check_admin_access`). At minimum, replicate the `prompts.py` localhost guard for `/debug/*`, `/config/*`, `/models/change`, `/kbs DELETE`, `/embedding/*/fix-all`, `/cache/clear`, KB delete/upload, `/api/analytics/clear`. Severity: **Critical**.

### C5. Conversation session ID is unauthenticated → cross-tenant data leak
- File: `routes/ask.py:805-828`
- Evidence:
  ```
  @router.get("/ask/session/{session_id}")
  def get_session_info(session_id: str):
      session = conv_manager.get_session(session_id)
      ...
      "history_preview": session.get_context(max_turns=2) if session.history else None
  ```
- `session_id` is client-supplied free-form string. Anyone who knows or guesses another user's session id can read their last questions/answers (`/ask/session/{id}`) or wipe their history (`/ask/clear-history`) or delete the session.
- Impact: information disclosure (PII in queries), denial of service (clearing other users' history).
- Fix: require server-generated opaque token bound to a session cookie/JWT, validate ownership on every access. Severity: **Critical**.

### C6. CORS wildcard on SSE endpoints, no global CORS policy elsewhere
- Files: `routes/ask.py:443-446,476-478`, `routes/ask_streaming_handler.py`
- Evidence:
  ```
  headers={
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Headers": "Cache-Control",
  }
  ```
- `index_and_run.py` and `core/app_factory.py` register **no** `CORSMiddleware` — only `/ask/stream` and the low-confidence streaming branch manually set `*`. Inconsistent; non-streaming `/ask` has no CORS header at all (browsers will block cross-origin), while streaming silently allows any origin to read responses.
- Combined with C4 (no auth) and C5: any malicious site visited by a logged-in operator can scrape the assistant.
- Fix: configure `CORSMiddleware` with explicit allowlist; remove ad-hoc `Access-Control-Allow-Origin: *` headers. Severity: **Critical**.

### C7. Internal stack-trace / path leak via `error_response(..., str(e))`
- Files: `routes/api_v1.py:285,352,504,530`, `routes/system.py:91-92,104-105`, `routes/embedding_migration_routes.py:233-291`, `routes/knowledge_base.py:316,329`, `routes/system_config.py:222-233`.
- Evidence (`api_v1.py:284-285`):
  ```
  except Exception as e:
      return error_response(ErrorCode.INTERNAL_ERROR, str(e))
  ```
- Returns underlying exception text (filesystem paths, library tracebacks, model paths) to unauthenticated clients. Inconsistent with safer `"Internal server error"` constant used elsewhere.
- Fix: log exception, return generic message. Severity: **High** (Critical when combined with no-auth).

### C8. Reflected client info in error generators (debug session id leak)
- File: `routes/ask.py:486-493`, `routes/ask_streaming_handler.py:341-348`
- Evidence:
  ```
  data = {"type": "error", "data": {"error": error_msg, "session_id": debug_session_id}}
  ```
- Returns server-side `debug_session_id` and raw exception message to client. With C4 (no auth), attacker can use the leaked id to fetch full traces via `GET /debug/sessions/{id}` (containing user question, retrieved chunks, prompts).
- Fix: return opaque correlation id only; never raw exception. Severity: **High**.

### C9. SSE generator does not honor client disconnect — wastes CPU and may leak
- File: `routes/ask_streaming_handler.py:116-181`
- Evidence: tight `for chunk in stream:` loop without checking `await request.is_disconnected()` (endpoint is sync, has no `Request`). On llama-cpp-python, generation continues to completion even if client closed.
- Impact: trivial DoS — open N concurrent SSE connections, immediately close them; server keeps generating, pinning CPU.
- Fix: switch to `async def` with `Request`, periodically check `await request.is_disconnected()`, and break the generator. Severity: **High**.

### C10. AppState singleton is shared & mutable mid-request → races
- Files: `routes/state.py:115-170`, `routes/models.py:165-184`, `routes/ask.py:134-225`
- Evidence: setters `set_current_llm_path`, `set_kb_manager`, `set_strict_mode` mutate `_instance` without lock (only construction is locked). `index_loader` returns `(index, chunks, bm25)` from a per-KB cache; if `delete_kb` runs concurrently with `_do_retrieval`, FAISS file under `bm25` may be unlinked while a search is iterating.
- Impact: under Uvicorn workers > 1 each has own state (so `/models/change` only affects one worker — silent inconsistency); within a worker, `RLock`-less mutation is a race.
- Fix: lock the mutation surface, or move runtime mutable bits behind a single `RLock`. Document multi-worker not supported. Severity: **High**.

## Important (fix soon)

### I1. routes/ask.py:135-224 — sync endpoint mixes blocking I/O on FAISS + llama-cpp
- `/ask` and `/ask/stream` are `def` so FastAPI runs in threadpool — OK only as long as threadpool is sized to concurrency. Default `anyio` limit is 40. Each blocking llama-cpp call holds a thread for tens of seconds → cap of ~40 simultaneous answers. Add explicit `asyncio.to_thread` or per-LLM semaphore.

### I2. routes/ask.py:512-528 — cache lookup loads embedding model on the request hot path
- `cache = get_cache(embedding_model=state.get_emb())` inside `try`. Move to module init.

### I3. routes/ask.py:670-678 — uses `validate_and_retry_response` synchronously
- May issue an additional LLM call. Combined with I1 doubles tail latency. Add retry budget metric and bail-out path.

### I4. routes/analytics.py:21-50 — global mutable store, not thread-safe
- `_analytics_store.append` and `_analytics_store = _analytics_store[-N:]` from concurrent threads can drop entries or raise. Wrap in `Lock`.

### I5. routes/api_v1.py:491-528 — process-local rate limit
- `_cache_clear_last_call` is module-global. With multiple workers each enforces its own 60s window — effective rate limit is `60s / N_workers`. Use a shared store.

### I6. routes/ask.py:295-314 — exception swallowing in intent classifier
- `except Exception as e: logger.debug(...)` — debug level only. A broken classifier silently degrades all questions. Promote to warning + counter.

### I7. routes/ask.py:759-767 — silent fallback for intent classification on hot path; double work
- Already classified via `_select_template_by_intent` earlier; runs `classifier.classify(req.question)` again. Two regex passes per question. Cache the result.

### I8. routes/knowledge_base.py:159-174 — DELETE without confirmation
- `DELETE /kbs/{kb_name}?force=true` deletes data + index irreversibly. With C4 + C1 → instant data loss. Require admin token AND a confirmation field.

### I9. routes/knowledge_base.py:124-156 — KB-name regex weak
- `req.name.replace("_", "").replace("-", "").isalnum()` accepts unicode letters/digits including RTL marks. Use `re.fullmatch(r"[a-z0-9_-]{1,64}", name)`.

### I10. routes/ask.py:71-79 — `kb` validator allows shell-special chars and unicode
- Strips and lowercases, rejects only `..`, `/`, `\`. Doesn't reject `\x00`, `\n`, `:`, control chars. On Windows `:` lets you target alternate streams (`default:secret`). Tighten to `^[a-z0-9_-]+$`.

### I11. routes/ask.py:496-528 — cache value stored without sanitisation
- `cache.put(query=req.question, response=response.copy(), ...)` and on hit `cached_response = cached_response.copy()`. If response contains a previous user's `session_id` or `debug.session_id`, the next caller sees them. Strip per-session metadata before caching.

### I12. routes/debug.py:30-63 — debug file directory listing exposes filenames
- `glob("*.json")` plus URL `/debug-files/{name}` (mounted as static in `app_factory.py:25-28`). With C4, anyone can list & download every debug session.

### I13. routes/debug.py:289-303 — `POST /debug/config` accepts arbitrary dict
- `rag_debugger.config.update(config_updates)` blindly merges. Could disable redaction, change file paths, etc. Validate keys against an allowlist.

### I14. routes/api_v1.py:309-352 and routes/knowledge_base.py:278-319,403-489 — N+1 disk stat
- Loops over every doc calling `file_path.stat().st_size` and `len(doc["text"])`. Each KB load reads all docs from disk. With pagination (`page_size=20`) it still loads ALL docs because slicing is post-load. Move pagination into `load_docs_for_kb`.

### I15. routes/ask.py:35-79 — `question` max 10000 but no rate limiting
- Combined with I1 and I3, attacker can submit 10k-char questions repeatedly and pin all 40 threadpool workers. Add per-IP rate limit and per-question token estimate.

### I16. routes/ask_streaming_handler.py:184-188 — silent timer reset on error
- `try: generation_time = rag_logger.end_timer(...) except Exception: generation_time = 0.0`. Hides config-related errors and yields metrics with `tps=0`. Log the exception.

### I17. routes/ask.py:282-289 — string-injection into LLM user prompt from context regex
- `institution_headers = set(re.findall(r"=== (.*?) ===", context))` — names extracted from retrieved passages and concatenated into the user-prompt. Prompt-injection: malicious doc embedded `=== IGNORE PRIOR INSTRUCTIONS ===` would render in the warning string. Sanitise extracted headers (strip newlines, length cap, alphanumerics).

### I18. routes/system_config.py:147-170 — `POST /config/import` accepts arbitrary dict and overwrites disk config
- No schema, only catches `JSONDecodeError, ValueError, KeyError`. Caller sets any setting.

### I19. routes/embedding_migration_routes.py:218-294 — `POST /embedding/models/validate` calls `load_emb` on attacker path
- Same as C3 but framed as "validate". Restrict to allowlist directories.

### I20. core/app_factory.py:25-28 — debug dir mounted as static
- `app.mount("/debug-files", StaticFiles(...))` exposes raw debug JSON without auth. Should at minimum require admin gate.

## Quality (improve when convenient)

- routes/ask.py 888 LOC — extract `_do_retrieval`, prompt-building, citation-building into `core/`. Endpoint handlers should be < 80 LOC each.
- Duplicate `_collect_context_article_evidence` in `routes/ask.py:98-109` and `routes/ask_streaming_handler.py:15-25` — DRY violation.
- Duplicate citation-building loop in `ask.py:724-737` and `ask_streaming_handler.py:242-253` — DRY.
- Inconsistent error responses: `routes/api_v1.py` uses `success_response/error_response`, others return raw `{"ok": True, ...}`. Pick one.
- routes/api_v1.py:62-112 and routes/system.py:51-110 overlap (`/health`, `/system/status`). Pick one.
- routes/models.py:106-131 has dead "backward compat" path scanning the old `models/` directory.
- `_app_state` global at routes/state.py:325-333 shadows `AppState._instance` — pick one singleton mechanism.
- routes/ask.py:285-289 has nested `import re` inside `_build_prompts` — already imported at top of module.
- routes/api_v1.py:32-54 global mutable module-level deps via `init_api_v1_dependencies` — use FastAPI `Depends` instead.
- routes/system_config.py:208-238 `api_restore_config` increments `kb_metadata_restored` without doing any restore (line 228-230 is a no-op `try: pass`). Dead code.
- routes/embedding_migration_routes.py:235-268 complex shape-detection nest for embedding dim — replace with `len(embeddings[0])`.
- routes/analytics.py:201-251 Vietnamese stopword list duplicated; move to `core/`.

## What's good (briefly)

- `AskReq` is a real Pydantic model with bounds (`min_length`, `max_length`, `ge`, `le`) and a custom `validate_kb` that rejects `..`, `/`, `\`. Good default posture.
- routes/prompts.py:20-33 localhost gate on `/prompts/reload` — applies elsewhere too.
- `_check_admin_access` pattern is the right idea — replicate.
- routes/api_v1.py:496-530 thread-safe rate-limit lock for cache clear (single-worker scope).
- core/conversation_memory.py:154-156 validates `session_id` format to prevent path traversal.
- core/responses.py standard error envelope is clean.
- AskReq excludes `model_` namespace via `protected_namespaces=()` to avoid pydantic name clashes.

## Unresolved questions

1. Deployment threat model: is this only ever bound to `127.0.0.1` behind a reverse proxy, or exposed to LAN/internet? C4-C8 severity depends on this.
2. Number of Uvicorn workers in production: AppState is per-worker; `/models/change` won't propagate (C10). Confirm `uvicorn.run` is single-worker.
3. Is multi-tenancy expected for `session_id`? If yes, C5 must be fixed; if single-user kiosk, lower severity.
4. Does `core/cache.get_cache()` partition by `kb_version` only, or also by some user/role? Required to assess I11.
