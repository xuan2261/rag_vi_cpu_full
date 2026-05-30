# State / Config / Persistence — Adversarial Review

Date: 2026-05-30 | Reviewer: code-reviewer (adversarial)
Scope: singletons, config, caches, stores, persistence in `core/` + `routes/state.py`
Deployment assumption (per CLAUDE.md): single-process uvicorn + daemon background threads.

## Summary (counts by severity)

| Severity | Count |
|---|---|
| CRITICAL | 1 (conditional on multi-worker) |
| HIGH | 4 |
| MEDIUM | 7 |
| LOW | 5 |

Verdict: DONE_WITH_CONCERNS. No corruption bug confirmed in the single-process model, but reranker double-load (HIGH) and the fixed-tmp atomic-write collision (CRITICAL only if ever run multi-worker) are real. Several unbounded-growth / hot-reload torn-read issues should be hardened.

---

## CRITICAL

### C1. Fixed-name `.tmp` in `atomic_write.py` corrupts under concurrent writers — CRITICAL iff multi-worker, else HIGH
`core/atomic_write.py:5` — `tmp = path.with_suffix(path.suffix + ".tmp")` uses a **deterministic** temp name per target. Two writers to the same target (e.g. two uvicorn workers each persisting `app_config.json`, or `model_performance.json`) write the SAME `xxx.tmp` concurrently, interleaving bytes, then both `os.replace` → the survivor publishes a half-written/garbled JSON. `load_config` then raises `ConfigCorruptedError` and the app refuses to start (`app_config.py:209-212`).

Note the irony: `core/_atomic_io.py` already implements the SAFE variant (unique `tempfile.NamedTemporaryFile`) but it is **only referenced by tests** (verified: no production import). The unsafe fixed-tmp module is the one wired into `app_config.py:134`, `model_performance_tracker.py:16`, `analytics_store.py:28`.

In the documented single-process deployment each manager serializes writes under its own lock, so collision needs two processes. The Phase-03 docstrings (`app_config_store.py`, `shared_store.py`) explicitly anticipate multi-worker — if that ships, this is data-loss CRITICAL.

Fix: delete `core/atomic_write.py` and repoint all imports to `core/_atomic_io.py` (unique tmp + same-dir + `os.replace`). One implementation, the safe one.

---

## HIGH

### H1. `load_reranker` has no lock — double-load + use-after-free swap
`core/model_initializer.py:321-384`. Unlike `load_llm` (line 91) and `load_emb` (line 274) which guard with `_cache_lock`, `load_reranker` mutates the module globals `_reranker_cache` / `_current_reranker_path` with **zero synchronization**.

Interleaving: two `/ask` requests miss the cache simultaneously (line 329). Both proceed. Thread A executes `del _reranker_cache; _reranker_cache = None` (line 358-360) while thread B is between its line-329 check and its FlagReranker construct. Outcomes: (a) two FlagReranker models instantiated into RAM (BGE reranker is multi-GB on CPU — memory spike / OOM on a box already holding LLM+emb), (b) a third request reading `_reranker_cache` during the `None` window gets `None` and silently runs with reranker OFF, (c) `_current_reranker_path` set before `_reranker_cache` in some paths → a reader sees matching path but stale/None object.

Fix: wrap the load body in `with _cache_lock:` with double-checked cache test, mirroring `load_llm`.

### H2. `SessionKBStore` grows unbounded — no cap, no scheduled eviction
`core/session_kb_state.py`. The store has `cleanup_expired()` (line 148) and a 30-min TTL, but grep confirms **no production code ever calls it** (only tests + a smoke stress test). There is also no `max_sessions` cap (contrast `ConversationManager.max_sessions=1000` + its daemon `_cleanup_loop`). Every distinct `session_id` adds a `SessionKBState` holding up to 3 float32 embeddings (`_CENTROID_WINDOW=3`) and never leaves `_sessions` until process restart. Slow but monotonic leak; on a long-running server with churning session ids it grows without bound.

Fix: either schedule `cleanup_expired()` on a daemon timer (reuse the conversation cleanup cadence) or enforce a max-entries LRU cap in `update()`.

### H3. `RAGConfig.reload()` torn reads — no lock around `_load_all`
`core/config_values.py:222-226`. `reload()` calls `load_dotenv(override=True)` then `_load_all()`, which reassigns ~60 instance attributes one-by-one with no lock. Request threads read `get_config().X` concurrently. A reader can observe a half-applied config: new `HYBRID_ALPHA` but stale `CACHE_TTL_SECONDS`, or mid-`mkdir`. Because callers cache individual attrs into local pipeline state, the mix can produce inconsistent retrieval behavior for the duration of the reload. No corruption, but non-atomic visibility of a "source of truth" singleton.

Fix: build a fresh dict/temp object in `_load_all` and swap a single reference under `_lock`; or guard `_load_all` and the hot read paths with the existing `_lock`.

### H4. Dual source of truth for context length — stale-read across config layers
`core/model_initializer.py:146-149` reads `app_config.get_setting("context_length") or config.CTX_LEN`. So the LLM `n_ctx` comes from `app_config.json` custom_settings, NOT from `CTX_LEN` env in `RAGConfig` (the declared "single source of truth", `config_values.py:81`). Changing `CTX_LEN` in `.env` and calling `RAGConfig.reload()` has **no effect** on a reloaded model — the JSON value wins silently. The `ModelSettings` docstring (`app_config.py:36-38`) claims runtime configs "moved to RAGConfig", but context_length was left behind in the JSON path. Confusing and a latent operator footgun.

Fix: pick one owner. If RAGConfig owns it, drop the `app_config.get_setting("context_length")` read; if app_config owns it, document that and stop advertising `CTX_LEN`.

---

## MEDIUM

### M1. Analytics buffer flush can drop newer events under sustained overflow
`core/analytics_store.py:128-165`. `flush()` snapshots `pending = list(self._buffer)`, writes to SQLite, then `popleft()`s `len(pending)` items. The buffer is a bounded `deque(maxlen=...)`. If `record()` appends during the SQLite write and the deque is full, maxlen evicts from the **left** — i.e. it silently discards some of the just-flushed `pending` items. The subsequent `popleft(len(pending))` then removes that many items from the *current* left, which now includes **newer, un-flushed** events. Net: newer telemetry lost without being persisted. Telemetry-only (non-critical data), but a real correctness bug under load.

Fix: track flushed items by identity/seq, or pop exactly the items flushed (e.g. rotate to a second deque before the SQLite write rather than popping a count afterward).

### M2. `app_config` getters read shared state without the lock
`app_config.py:244-248` (`get_model_settings`), `263-267` (`get_ui_settings`), `325-350` (`get_setting`). Writers (`set_setting`, `reset_to_defaults`, `import_config`) mutate under `self.lock`; readers don't acquire it. `reset_to_defaults`/`import_config` replace `self.config` wholesale (atomic ref swap, tolerable), but `update_*_settings` mutate nested dataclass fields in place — a concurrent reader iterating `custom_settings` during a dict mutation can hit `RuntimeError: dictionary changed size during iteration`. Low probability single-process but legitimate.

Fix: take `self.lock` in the read paths, or return defensive copies.

### M3. `context_length` type coercion missing on the LLM path
`model_initializer.py:148`. `get_setting("context_length")` returns the raw JSON value. The API layer validates it as int (`system_config.py:62`, `ge=512`), but `set_setting`/`import_config` store arbitrary values with no coercion. A string `"16384"` (e.g. injected via `import_config`) flows straight into `Llama(n_ctx=...)`. Depending on llama-cpp-python version this raises or misbehaves at model load.

Fix: coerce + validate (`int(...)`, range check) at the read site before passing to `Llama`.

### M4. KB descriptor reads are lock-free vs. background recompute writes
`descriptor_crud.py:25-37` (`_load_metadata`) and `135-151` (`get_descriptor`) read `kb_metadata.json` without `self.lock`, while `recompute_stale_descriptors` (line 185, run on the `kb_descriptor_executor` from `rebuild_kb_routing_components`, `state.py:510`) writes via `set_descriptor_vector` under the lock. The write is atomic (`_save_metadata` temp+`replace`, line 47 — but uses the same fixed-`.tmp` pattern as C1), so a reader sees old-or-new file, not a torn file. Acceptable in single-process. Flagged because: (a) it shares the C1 fixed-tmp pattern, and (b) read-during-rebuild can transiently mix a new `kb_router` (already swapped, `state.py:503`) with not-yet-recomputed descriptors — routing may briefly use stale vectors. Functional, not corrupting.

### M5. Conversation lost-update at the 30-min idle boundary (legacy in-memory mode)
`conversation_memory.py`. Production wires `get_conversation_manager()` with **no `db_path`** (verified `index_and_run.py:439`), so the SQLite path is dormant and the legacy in-memory dict is live. `save_exchange` (line 347) holds the lock for `get_or_create_session` + `add_exchange`, which is safe. But `get_history`/`get_session` callers elsewhere retrieve a `session` reference, the lock releases, and `_cleanup_expired` (line 387, every 5 min) can `del self.sessions[sid]` for that exact session. A request still holding the reference appends to a now-orphaned deque; next turn re-creates an empty session → that turn's history is silently lost. Narrow timing window; no disk zombie since `storage_dir` is None in prod.

Fix: re-check membership under lock before mutate, or have `add_exchange` go through the manager lock.

### M6. `model_state_store` TTL cache hands out shared mutable dicts
`model_state_store.py:84-101`. `get_current_model` returns `entry["value"]` — the same parsed dict object to every caller within the 5s TTL. If any caller mutates the returned dict, all subsequent readers see the mutation. Currently callers treat it read-only, so latent.

Fix: return a copy, or freeze.

### M7. `model_performance_tracker` writes the full JSON on a 1s throttle, holding the lock to snapshot
`model_performance_tracker.py:413-443`. `save_data` snapshots the entire benchmark structure (up to 1000 metrics × N types × M models) under `self.lock`, then writes outside the lock (good). But `register_model` forces a write (line 108) and `end_session`/`record_metric` trigger throttled writes. Snapshot cost is O(total metrics) under lock on every model load. Fine at current cadence; would bite if `record_metric` were ever moved onto the per-request hot path. Note also it does NOT raise on corrupt load (line 483, prints + continues empty) — inconsistent with `app_config`'s fail-loud `ConfigCorruptedError`.

---

## LOW

### L1. Two RAGConfig singletons can diverge after `reset()`
`config_values.py`: `RAGConfig.__new__` caches on `cls._instance` (line 31); the module accessor caches on global `_config` (line 304-311). `RAGConfig.reset()` (line 38) clears only `cls._instance`, not `_config`, so post-reset `get_config()` returns the stale object. Test-only impact, but a genuine inconsistency — pick one cache.

### L2. `AppState` setters are lock-free
`state.py:105-196`. All `set_*` mutate instance attrs with no lock; `rebuild_kb_routing_components` (line 485) swaps `kb_router` + touches `chitchat_gate` non-atomically. CPython ref-assignment is atomic so readers get old-or-new (no tear), but the multi-field rebuild has no all-or-nothing guarantee. Document the "startup-mostly, single-writer" assumption or add a lock if runtime model-swap becomes concurrent.

### L3. `EmbeddingCache` keys on a 16-hex-char SHA256 prefix
`embedding_rerank_cache.py:41` (and `cache.py:97`, RerankCache:114-118). 64-bit truncated digest → birthday collisions at ~4 billion entries; irrelevant at 5k–50k cache sizes, but a silently-wrong-answer vector if maxsize ever grows. Note it.

### L4. `safe_int`/`safe_float` strip inline `#` comments from env values
`config_helpers.py:15,26,51,58`. `value.split("#")[0]` means an env value legitimately containing `#` (unlikely for numerics, but possible for `safe_str` paths/prompts) is truncated. Edge case for path-like settings.

### L5. `_atomic_io.py` dead in production
`core/_atomic_io.py` is the safer atomic writer but only tests import it (verified). Either adopt it (see C1) or remove to avoid confusion about which is authoritative.

---

## Positive observations

- Conversation sliding window is correct: `window_size=10` → `deque(maxlen=20)` (10 user+assistant exchanges), `get_context(max_turns=5)` slices last `2*5` messages. The "10 exchanges" claim holds (`conversation_memory.py:53,189,280`).
- `safe_bool` correctly rejects truthy-string traps: `"false"/"0"/"no"/"off"` → False (`config_helpers.py:49-52`). No `bool("false")==True` bug.
- `SessionKBStore.update/should_inherit/unlock/cleanup_expired` are all `RLock`-guarded and `cleanup_expired` snapshots `list(self._sessions.items())` before mutating — no "dict changed size during iteration" (`session_kb_state.py:148-156`).
- `load_llm`/`load_emb` use proper double-checked locking and restore the previous model on load failure (`model_initializer.py:90-93,138-224,273-311`).
- SQLite stores use `BEGIN IMMEDIATE` to avoid SHARED→RESERVED upgrade races, WAL + busy_timeout, and reject UNC paths (`shared_store.py:108-203`). `open_durable_immediate` is the right primitive for RMW.
- `app_config` fails loud on corruption (`ConfigCorruptedError`) rather than silently resetting user config.

---

## Unresolved questions

1. Is multi-worker uvicorn ever used? CLAUDE.md says single-process, but Phase-03 modules (`app_config_store.py`, `shared_store.py`, `conversation_cleanup.py` WORKER_INDEX) are built for multi-worker. The severity of C1 hinges entirely on this. If single-process is guaranteed, C1 downgrades to HIGH.
2. Is the SQLite-backed `ConversationManager` (db_path set) intended to replace the in-memory path? Production passes no `db_path`, so all the H6-conc SQLite logic is currently dormant — is that intentional for this deployment, or a wiring miss?
3. Should `model_performance_tracker` (JSON) and `AppConfigManager` (JSON) be retired in favor of the SQLite stores (`model_metrics_store`, `app_config_store`) that already exist? Two parallel persistence stacks for the same data is a maintenance and correctness hazard.
