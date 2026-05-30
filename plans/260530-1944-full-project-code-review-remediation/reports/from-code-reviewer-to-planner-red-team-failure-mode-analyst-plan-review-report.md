# Red-Team Plan Review — Failure-Mode Analyst (Flow Tracer)

Plan: `plans/260530-1944-full-project-code-review-remediation/` (plan.md + phase-05..08 deep-traced)
Lens: Murphy's Law — race / data-loss / cascading-failure / recovery-gap / rollback-hole.
Method: traced execution + data flow end-to-end against live source. Every finding grep/read-verified.

---

## F1 — CRITICAL — Phase 08 backgrounds a rebuild that has NO atomicity/rollback; failure leaves a corrupt index invisibly

`build_index_for_kb` (`index_and_run.py:352-360`) overwrites the LIVE artifacts in place, no temp+rename:
- `faiss.write_index(index, str(fi))` (`:352`) clobbers the live FAISS index directly.
- `mj.write_text(...)` (`:353`) clobbers metadata directly.
- bm25 pickle written at `:359`.
- `clear_index_cache(kb)` runs only at `:382` — i.e. **only on success**.

Failure scenario: encode OOM at `:342`, or any exception between `:352` and `:359`, leaves FAISS updated but BM25/metadata stale → vector count vs corpus mismatch. Today this throws an HTTP 500 the admin sees. Phase 08 (`phase-08:18,26`) moves this to a background future and returns `202` immediately — the admin now only learns via polling, the partial-write corruption is **silent**, and because `clear_index_cache` never ran, the in-memory cache may still serve the OLD index while disk holds a NEW-partial one → next reload picks up mismatched state. Phase 08's only risk note (`phase-08:58`) covers *concurrent* rebuilds, never the single-rebuild rollback hole. Backgrounding strictly worsens an existing recovery gap.
Fix the plan: Phase 08 must add build-to-temp-dir + atomic swap (or snapshot/restore on failure) BEFORE backgrounding, and run `clear_index_cache` in a `finally`.

## F2 — HIGH — Phase 07 M1 targets the wrong function; the TDD test cannot fail-first

`phase-07:21,26,34` says thread `alpha` into `hybrid_search` → `calculate_hybrid_score` at `core/search.py:455`. Flow trace says otherwise:
- Live path `routes/ask_pipeline.py:161` calls `state.hybrid_search(...)` **without** alpha.
- `state.hybrid_search` → `core/pipeline_executor.py:120`. That function **already** accepts `alpha=None` (`:122`), defaults to `_cfg.HYBRID_ALPHA` (`:131-132`), and applies it **inline** at `:231` (`alpha*fa + (1-alpha)*...`). It does NOT call `search.py:455`.
- `core/search.py:455 calculate_hybrid_score` is a separate helper the live fusion never invokes.

Consequences: (a) the implementer editing `search.py:455` changes a function off the live path — the recurring "compute-but-never-wire" defect repeated. (b) the proposed TDD test `test_alpha_changes_fused_scores` calls `hybrid_search` with alpha 0.7 vs 0.85 (`phase-07:46`) — but `hybrid_search` already honors `alpha`, so the test **passes on current code** and violates the "write failing test first" rule. The real defect is the *caller* (`ask_pipeline.py:161` / `base_pipeline.py:57`) not forwarding intent alpha into the already-capable `hybrid_search`. Re-point the phase at the call sites and write the failing test at the caller layer.

## F3 — HIGH — Phase 05 M12 rests on a false "dead code" claim; deleting `atomic_write.py` breaks the green baseline

`phase-05:25,30,62` calls `core/_atomic_io.py` "currently dead code — 0 importers" and proposes deleting `core/atomic_write.py`. Both halves are wrong:
- `_atomic_io.py` HAS importers: `tests/test_atomic_io_replaces_target_no_partial_on_crash.py:4` and `tests/test_atomic_io_write_text_atomic_basic.py:3`. Not dead.
- Deleting `core/atomic_write.py` breaks two tests that import it directly: `tests/test_atomic_write_helper_extraction_preserves_sprint1_behavior.py:4` and `tests/test_model_performance_tracker_throttle_4_thread_race.py:21`. Both go ImportError → the "~1497 tests stay green after each phase" invariant (`plan.md:58`) is violated, and the phase never lists updating/removing them.

Signature note (lower risk but verify): `atomic_write._write_text_atomic(path, content)` requires a `Path` (uses `path.with_suffix`, `core/atomic_write.py:5`); `_atomic_io._write_text_atomic(path, text, *, encoding)` (`core/_atomic_io.py:4`) takes str-or-PathLike. The three prod callers (`app_config.py:234`, `analytics_store.py:226`, `model_performance_tracker.py:443`) pass positionally so they survive a swap — but only the minimal `mkstemp`-in-place fix is genuinely zero-regression. Drop the delete; keep `atomic_write.py`, give it a unique tmp suffix.

## F4 — MEDIUM-HIGH — Phase 05 H3 "mirror llm/emb exactly" contradicts the actual reranker code; failed swap loses the working model

`phase-05:28,69` says wrap `load_reranker` in double-checked locking and "mirror existing pattern exactly." But `load_reranker` does NOT mirror llm/emb today: `load_llm`/`load_emb` save the previous cache and **restore on failure** (`model_initializer.py:139,219,297,307`). `load_reranker` nulls the cache up front (`:358-360 del _reranker_cache; _reranker_cache = None`) then on failure just returns `None` (`:381,383`) — the previously-working reranker is gone. Adding only a lock (the phase's sole H3 task) fixes the double-load OOM but leaves this recovery gap: a failed swap to a bad reranker path silently disables reranking until restart. Either the phase must also add save/restore-on-failure (then it truly mirrors llm/emb), or it must stop claiming "mirror exactly." No deadlock risk found — `load_reranker` only calls `get_config()` and `FlagReranker(...)`, neither re-acquires the cache lock; a separate `_reranker_cache_lock` is reentrancy-safe.

## F5 — MEDIUM — Phase 08 "mirror go-live" is inconsistent with go-live's actual shape; shared 2-worker pool starves transitions

`phase-08:23,26,33` says reuse the go-live background mechanism and return a `job_id`. Traced go-live:
- Registry is keyed by **kb_name**, a single `(fut, time)` tuple: `state.kb_precompute_status[kb_name] = (fut, time.time())` (`knowledge_base.py:674`); status read at `:688-704`. There is no `job_id` concept.
- Executor is `ThreadPoolExecutor(max_workers=2)` shared on `AppState` (`routes/state.py:96-97`).

Two failures: (a) modeling jobs by `job_id` while "mirroring" a kb_name-keyed single-slot registry is contradictory — a second `/build-index` for the same KB overwrites the tuple and orphans the first future's status. (b) `/fix-all` rebuilds ALL KBs and can hold both of the 2 workers for minutes, starving real `/kbs/{kb}/go-live` transitions on the same pool. The plan reuses the executor without noting this contention or sizing. Decide: per-kb_name single-flight (matches go-live) vs a real job table — not both — and isolate fix-all from the go-live pool.

## F6 — MEDIUM — Phase 07 M13 creates a DISAMBIGUATE dead-end for single-KB deployments (ungated behavior change)

`core/kb_router.py:222` returns `SILENT` for the 1-candidate branch with no `abs_floor` gate. `phase-07:27` adds: below floor → `DISAMBIGUATE`. Flow trace for a deployment with exactly one go_live KB: every query has one candidate. A low-similarity (off-topic) query now returns `DISAMBIGUATE` (`:233`) — but there is nothing to disambiguate *to*; one KB → dead end / no answer where the system previously answered. `phase-07:65` only asks for a test that a relevant single candidate still routes; it never resolves the off-topic single-KB UX. This silently changes routing for one-KB installs yet M13 is NOT in the gated set (Phases 10/11/12, `plan.md:48`). Either gate M13 on user confirmation or special-case single-go_live-KB to keep answering.

## F7 — MEDIUM — Phase 05 M4 underestimates scope: a singleton config cannot be reference-swapped

`phase-05:24,29` prefers "build a new state dict and swap a single reference" for `RAGConfig.reload()`. But `RAGConfig` is a singleton whose consumers hold `self` directly (project CLAUDE.md: "moi module dang giu reference se thay doi ngay"), and `_load_all` writes ~60 individual `self.X = ...` attributes (`config_values.py:52-220`), several derived (`:60-61`) or file-loaded (`SYSTEM_PROMPT` at `:212`). You cannot swap the object reference readers already hold; build-then-swap would require routing every `config.X` read through an inner swappable dict — a repo-wide change. The realistic, in-scope fix is the lock-around-bulk-reassign alternative the phase lists second. The phase should pick the lock variant and drop the "lower risk" framing on the swap, which is actually the higher-effort, higher-blast-radius option here.

## F8 — MEDIUM — Phase 06 LRU recency is not refreshed on reads; ambiguous sweeper mechanism

`SessionKBStore` uses `threading.RLock` and all paths are guarded, so the background sweep adds no new race (`session_kb_state.py:75,148-156`). Two gaps remain:
- LRU eviction (`phase-06:23`) keys on `last_updated`, but `last_updated` is bumped only in `update()` (`:107`); `get()` (`:77`) and `should_inherit()` (`:122`) read without refreshing it. A conversation kept alive via inherited-lock reads (pronoun follow-ups) can be evicted as "least-recently-updated" under cap pressure → lost KB lock mid-conversation. Eviction must consider read-recency, or reads must touch `last_updated`.
- `phase-06:23` offers "asyncio task OR daemon thread" without choosing. Under single-worker uvicorn the asyncio task shares the request event loop; a blocking lock/`np.vstack` sweep is acceptable only if kept tiny. The phase should commit to one mechanism and specify the cancellation hook (`phase-06:55` flags shutdown but leaves the choice open).

---

## Severity roll-up
- CRITICAL: F1 (Phase 08 corrupt-index rollback hole).
- HIGH: F2 (Phase 07 alpha wrong-target + non-failing TDD), F3 (Phase 05 false dead-code claim breaks baseline), F4 (Phase 05 reranker no restore-on-failure).
- MEDIUM: F5 (Phase 08 go-live mismatch + pool starvation), F6 (Phase 07 single-KB disambiguate dead-end), F7 (Phase 05 M4 swap infeasible for singleton), F8 (Phase 06 LRU recency + sweeper ambiguity).

## Unresolved questions
1. Is `core/search.py:455 calculate_hybrid_score` reachable on ANY live path, or fully dead? (F2 — determines whether to fix or delete it.)
2. For single-go_live-KB deployments (F6): is "refuse to answer off-topic" desired, or should one-KB always route? Needs product decision.
3. Phase 08 (F5): per-KB single-flight (cheap, matches go-live) vs a job table — which does the admin UI expect?
