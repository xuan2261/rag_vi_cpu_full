# State & Infrastructure Review

**Scope:** core/{config_values, app_config, config_helpers, rag_context, kb_manager, kb_utils, cache, embedding_rerank_cache, model_initializer, model_loader, model_performance_tracker, conversation_memory, prompt_manager}.py
**LOC reviewed:** ~3,968
**Adversarial scenarios considered:** 100 concurrent /ask, prompt hot-reload mid-streaming, KB create+delete races, cache poisoning, OOM via conversation memory, model_performance.json write storm.

---

## Critical (concurrency / security — must fix before merge)

### C1. `AppConfigManager.save_config()` writes without lock and without atomicity → JSON corruption
**core/app_config.py:173-198, 300-302**

```python
# set_setting()
with self.lock:
    ...
# Save config outside of the lock to prevent deadlock
result = self.save_config()      # ← UNLOCKED
```
```python
def save_config(self) -> bool:
    ...
    with open(self.config_file, 'w', encoding='utf-8') as f:
        json.dump(config_dict, f, ...)   # non-atomic, no lock
```

Two concurrent `set_setting()` calls (e.g. UI saves theme + KB switch) race in `save_config`. Both run `to_dict()`, both open `app_config.json` in `'w'` mode, both write — second writer wins, but if a write is interrupted the file becomes truncated/invalid JSON. On next startup `load_config()` falls back to defaults silently → user loses all settings.

The "deadlock" comment is misleading: the lock is `RLock`, so re-entry is safe. The real bug is that `save_config` snapshots `self.config` *outside* any lock, so a concurrent writer can mutate the dataclass mid-snapshot.

**Fix:** hold `self.lock` across the entire serialize+write, and write atomically (temp file + `os.replace`).

---

### C2. `kb_name` flows directly into filesystem paths → path traversal
**core/kb_manager.py:109-120, 281-301**

```python
def _get_kb_paths(self, kb_name: str) -> Tuple[...]:
    kb_data_dir = self.data_dir / kb_name if kb_name != "default" else self.data_dir
    kb_index_dir = self.index_dir / kb_name
    ...
def delete_kb(self, kb_name, force=False):
    ...
    if kb_index_dir.exists():
        shutil.rmtree(kb_index_dir)
    if kb_name != "default" and kb_data_dir.exists():
        shutil.rmtree(kb_data_dir)
```

If a route accepts `kb_name` from the network (e.g. `POST /kbs` with `{"name": "../../models"}`), `Path("data") / "../../models"` resolves to a path *outside* `data_dir`. `delete_kb` then `shutil.rmtree`s it. Same for `create_kb` (creates dirs anywhere), and `kb_name="."` would `rmtree` the whole `data/` directory.

`kb_exists()` doesn't help — it checks `kb_name in list_kbs()`, but `list_kbs` returns existing on-disk dirs, so a freshly-created traversal path passes the check on second call.

**Fix:** validate `kb_name` against `^[A-Za-z0-9_-]{1,64}$` at entry; assert resolved path is `is_relative_to(self.data_dir)` / `is_relative_to(self.index_dir)` before any FS op.

---

### C3. `ModelPerformanceTracker.save_data()` called on every metric without lock — concurrent JSON corruption + I/O storm
**core/model_performance_tracker.py:106, 176, 204, 406-431**

```python
def end_session(...):
    with self.lock:
        ...   # mutate benchmark
    self.save_data()      # ← unlocked, non-atomic
```

Every `start_session` / `end_session` / `record_metric` triggers a full rewrite of `model_performance.json`. Under 100 concurrent /ask requests:
1. 100 threads enter `save_data()`, each iterates `self.benchmarks` (mutated by other threads inside `with self.lock`) → `RuntimeError: dictionary changed size during iteration`.
2. Multiple `open(..., 'w')` clobber each other → truncated JSON. Next startup silently resets all history (line 468 `except Exception: print(...)`).
3. The file grows linearly with traffic (1000 metrics × 4 types × N models, fully serialized every call). With even modest QPS this is a wall-clock killer on CPU-only deployment.

**Fix:** (a) move write inside the lock; (b) atomic write (temp + replace); (c) debounce — write at most every N seconds or on shutdown only.

---

### C4. `PromptManager.reload()` clears templates without a lock — in-flight requests get the fallback template
**core/prompt_manager.py:148-166, 121-146**

```python
def reload(self):
    old_count = len(self.templates)
    self.templates.clear()      # ← no lock; no atomic swap
    self._load_all_templates()
```

While reload runs (file I/O + YAML parse, easily 50–200 ms), any concurrent `get_template(name)` sees an empty `self.templates`, takes the "Template not found" path (line 133-144), and returns the hard-coded fallback prompt (line 140-144). For a streaming /ask request mid-flight that means: the `qa_legal` system prompt is silently swapped to a generic Vietnamese fallback — wrong intent, no citation contract. User-visible quality regression with no error surfaced.

**Fix:** build a new `dict` locally, then atomically swap (`self.templates = new_templates`) under a lock; `get_template` should read under the same lock or use an immutable snapshot.

---

### C5. `ConversationManager.save_exchange` mutates session outside the manager lock — race with cleanup
**core/conversation_memory.py:202-210, 241-254**

```python
def save_exchange(self, session_id, user_msg, assistant_msg):
    session = self.get_session(session_id)   # acquires + releases lock
    if session:
        session.add_exchange(user_msg, assistant_msg)   # ← no lock
        if self.auto_save and self.storage_dir:
            self._save_session(session)                  # ← no lock
```

`_cleanup_expired` (background thread, every 5 min) holds `self._lock` and calls `del self.sessions[sid]`. Meanwhile, a request handler that already grabbed `session` reference proceeds to `add_exchange` (modifying a `deque` that's still alive) and then `_save_session` writes the just-deleted session back to disk. Result: zombie session files reappearing on disk, possibly outliving the deletion semantic; on next `_load_sessions()` the "deleted" session is restored.

`session.add_exchange` itself is not thread-safe either — two requests sharing one `session_id` race on `deque.append` and `last_active`.

**Fix:** guard the read-modify-write under `self._lock`, or use per-session locks.

---

### C6. `RAGCache.get` rebuilds nothing but reads `_semantic_embeddings` lock-free path is OK; `_invalidate_kb` mutates `_semantic_entries` while holding only RLock — but `_rebuild_semantic_index` does `np.vstack` on each `put` → O(n) per write under contention
**core/cache.py:198-204, 205-215**

```python
self._semantic_entries.append(entry)
self._rebuild_semantic_index()   # vstack of every entry, every put
```

Not strictly a correctness bug (lock is held), but with `CACHE_MAX_ENTRIES=5000` (config_values.py:165) every cache miss does a 5000×768 `np.vstack` while holding `self._lock`. All readers block. Under 100 concurrent users with sub-second LLM responses this serializes the entire pipeline on the cache lock.

**Fix:** maintain `_semantic_embeddings` incrementally (`np.vstack([_semantic_embeddings, new])` only, drop rows on eviction); or rebuild only every K writes.

---

## Important

### I1. `RAGConfig.reload()` does `_load_all` with no lock — partial state visible to readers
**core/config_values.py:214-218, 52-212**

`reload()` overwrites ~60 attributes one by one; concurrent readers (e.g. `get_config().HYBRID_ALPHA` inside a request) can observe a half-applied config. Worst case: a reader reads new `RERANKER_MAX_CANDIDATES=15` but old `RERANKER_MIN_PASSAGES=2`, violating an implicit invariant.

**Fix:** load into a fresh dict, swap under `_lock`; or hold `_lock` for the entirety of `_load_all`.

---

### I2. `model_initializer` global state is not the same instance as `RAGContext` cache
**core/model_initializer.py:19-27, 70-254** vs **core/rag_context.py:51-56**

`load_llm` mutates module-global `_llm_cache`; `RAGContext` has its own `_llm_cache: Any = None` (never populated by `load_llm`). `RAGContext.clear_llm_cache()` clears the *context* slot, leaving the actual model alive in `model_initializer._llm_cache`. Same for embeddings.

If anyone wires "Switch model" UI through `ctx.clear_llm_cache()`, the cached model never frees and the next `load_llm` reuses the old model (the path comparison in line 84 still matches). This is a hidden hot-reload-of-model bug.

**Fix:** either route all caching through `RAGContext` (recommended — that was the stated DI goal) and remove module globals from `model_initializer`, or document `clear_llm_cache` as no-op and remove it.

---

### I3. `load_llm` failure path leaks the freshly-allocated llama on rare race
**core/model_initializer.py:132-218**

```python
previous_llm = _llm_cache
previous_path = _current_llm_path
_llm_cache = None
...
try:
    _llm_cache = Llama(**llama_kwargs)   # heavy allocation
except (TypeError, ValueError) as e:
    if "type_k" in llama_kwargs ...:
        try:
            _llm_cache = Llama(**llama_kwargs)   # second attempt
```

If the first `Llama()` partially succeeds (mmap'd memory acquired) then raises, Python GC will eventually free, but `_llm_cache` was set to `None` before. With `LLM_USE_MLOCK=True` (config_values.py:93), partial mlock pages may not be released until process exit — concrete risk of "not enough memory" on the retry path.

Lesser severity than C1-C5 because lock is held; still worth a `del` or explicit gc.collect on the failed instance.

---

### I4. `ConversationManager` storage_dir + session_id → predictable filenames
**core/conversation_memory.py:262-303, 216-221**

Validation regex `^[a-zA-Z0-9_-]{1,64}$` (line 22) is correct and applied in `get_or_create_session`, but `get_session`/`delete_session`/`save_exchange`/`clear_session_history` accept arbitrary `session_id` and pass it to `_delete_session_file` / `_save_session` which build `self.storage_dir / f"{session_id}.json"`. A caller passing `"../keys"` to `delete_session` would `unlink` the wrong file (line 301).

Currently routes likely only pass the IDs they got from us, but defense in depth requires validation at every public method.

**Fix:** call `_validate_session_id` at the top of every public method that accepts `session_id`.

---

### I5. `_calculate_model_hash` for single-file models reads the whole file (potentially several GB)
**core/kb_manager.py:122-145**

```python
if model_path_obj.is_file():
    with open(model_path_obj, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()
```

Currently the only caller passes `embedding_model_path` (typically a directory containing `config.json`), but the branch exists and would OOM on a 4 GB GGUF. Either remove the branch or stream in chunks.

---

### I6. `KBMetadata.from_dict` silently discards unknown fields, `KBConfig` does not
**core/kb_manager.py:65-71** vs **core/kb_manager.py:74-91**

`KBMetadata.from_dict` filters unknown fields; `KBConfig` constructed via `KBConfig(**data)` in `migrate_legacy_kb` line 459 (and elsewhere) — any `kb_config.json` carrying old fields after a future schema change will throw `TypeError: __init__ got unexpected keyword argument`. Inconsistent backward-compat handling.

---

### I7. `RAGContext.get_instance()` is not actually thread-safe
**core/rag_context.py:94-99**

```python
@classmethod
def get_instance(cls) -> "RAGContext":
    if cls._instance is None:
        cls._instance = RAGContext()   # no lock here
    return cls._instance
```

Two threads racing on first call both invoke `RAGContext()`. The `__new__` double-checked lock makes it return the same `cls._instance`, but `__init__` body runs twice (line 44 sets `_initialized` AFTER the early return check, and `_lock` etc. could be reassigned). Worst case: two threads each call `__init__`, second one re-creates `_cache_lock = threading.Lock()` *while a third thread already holds the previous one* → silent loss of mutual exclusion.

**Fix:** wrap `get_instance` body with `cls._lock`, mirror the `__new__` double-check pattern.

---

### I8. `KBManager.get_kb_info` does multi-file disk scan with no result caching
**core/kb_manager.py:175-226**

`rglob("*")` over `kb_data_dir` runs `stat()` on every PDF/DOCX. For a KB with thousands of documents, every `/kbs` request re-scans the filesystem. `get_statistics()` (line 542) calls `get_kb_info` for *every* KB. Trivial to DOS by hammering `/kbs`.

**Fix:** cache the heavy "document_count / total_size_bytes" with a 30s TTL; have `update_kb_metadata` invalidate.

---

## Quality

### Q1. Duplication between `cache.py` and `embedding_rerank_cache.py`
- Both files have an `_make_key` using SHA-256 truncated to 16 chars.
- Both implement TTLCache fallback.
- `RerankCache._make_key` does `query.strip().lower()` (case-insensitive query) and `doc_text.strip()` (case-sensitive doc) — asymmetric, undocumented; could be intentional but smells like a copy-paste artifact.

### Q2. `model_performance_tracker.py` (472 LOC) is over-engineered for the use case
- Trend slope, percentiles, "performance grade", recommendations engine — none of which are surfaced anywhere in the routes (verified via grep: only `model_tracker.register_model`, `start_session`, `end_session` are used).
- Drop everything except register/start/end. Persist the metrics inside the lock. Saves ~250 LOC and the bug in C3.

### Q3. `RAGContext` is a 100-attribute service locator masquerading as DI
**core/rag_context.py:43-92** — 30+ setter/getter pairs for callables. Any new function added to the system needs three places: setter, getter, init kwarg. This is the opposite of dependency injection — it's a global registry with type erasure (`Optional[Callable]`). Tests can't substitute one function without resetting the entire singleton.

Smaller proposal: hold a single `services: Dict[str, Any]` and let modules pull what they need. Or just use plain module imports (KISS) — most of the state isn't request-scoped.

### Q4. Dead/legacy code in `KBManager`
- `migrate_legacy_kb`, `is_legacy_structure`, `auto_migrate_all_legacy`, `get_kb_paths_legacy` — designed for the v1.0 → v2.0 schema migration. After the migration ran, this is permanent dead weight. Verify no production KB still uses legacy structure (grep `regulations_*.faiss` in `index/`); if not, delete ~120 LOC.

### Q5. `config_helpers.safe_int/safe_float/safe_bool/safe_str` strip inline `#` comments from env values
**core/config_helpers.py:13, 27, 51, 58** — env vars from `.env` files don't normally carry inline comments after `dotenv` parsing, but stripping them defensively is fine. Just note: if an actual value contains `#` (e.g. a path), it'll be silently truncated. `MODELS_DIR=/path/with#hash` becomes `/path/with`.

### Q6. `app_config.py` `set_setting`'s "Save outside lock to prevent deadlock" comment is wrong
The lock is `RLock` (line 135). Re-entry from the same thread does not deadlock. The comment is misleading and the resulting bug is C1.

### Q7. `RAGCache.get` increments `total_queries` even when `enabled=False` only after early return — actually it returns before, OK. But `stats.misses` is bumped after the early-return for disabled, so disabled cache reports zero queries — fine, but `hit_rate` divides by `total_queries`; with disabled cache the stat shows hit_rate=0 instead of N/A. Cosmetic.

### Q8. Inconsistent use of `Lock` vs `RLock`
- `cache.RAGCache._lock` = RLock ✓
- `cache._cache_lock` (singleton) = Lock — fine
- `RAGContext._lock` (class) = Lock; `_cache_lock` (instance) = Lock
- `AppConfigManager.lock` = RLock ✓
- `KBManager.lock` = Lock — `delete_kb` doesn't call any locked method, OK
- `ConversationManager._lock` = RLock — used recursively? not currently, but harmless
- `ModelPerformanceTracker.lock` = Lock — fine if save is moved inside

No bugs from this directly, just inconsistent.

---

## What's good (briefly)

- `PromptManager` uses `yaml.safe_load` (no RCE risk).
- `cache.py` and `embedding_rerank_cache.py` use `cachetools.TTLCache` properly with graceful fallback.
- `ConversationManager` validates `session_id` against a tight regex at the create path.
- `RAGConfig.safe_*` helpers correctly default on `ValueError` / `TypeError`.
- `model_initializer.load_llm` correctly restores previous model on load failure.
- `EmbeddingCache` uses `OrderedDict.move_to_end` for true O(1) LRU.
- `RAGCache._invalidate_kb` snapshots `_exact_cache.items()` via `list()` before mutating — avoids "changed during iteration".
- KB-version-based cache invalidation (cache.py:134-136) is the right design.

---

## Unresolved questions

1. **C2 path traversal** — does any route accept `kb_name` from network input without validation? (Did not look at `routes/knowledge_base.py` per scope, but this is the pivotal risk.) Recommend reviewer of route layer to confirm.
2. **C3 perf tracker** — is `model_performance.json` actually used by any UI/route, or is it write-only telemetry? If unused, delete.
3. **I2 model cache split** — was the duplication between `model_initializer` and `RAGContext` model slots intentional during the refactor, or stale code? Need git history check.
4. **Q4 legacy migration** — production data path: is any deployed KB still on v1.0 (`regulations_*.faiss`)? If no, drop the migration code.
5. **C5 conversation memory** — do routes ever call `save_exchange` from the streaming path while the cleanup thread is running? In the current setup with 5-min cleanup interval and 30-min timeout, the window is small but real.
