"""Phase 03 Cycle 7 — PromptManager atomic swap + reload_signals.

Two new contracts:
  1. Concurrent reload + get_template must NEVER yield empty/missing templates
     (build-new-dict → swap-reference under RLock; readers see old or new, never
     a half-cleared dict).
  2. reload() writes a row to reload_signals(component='prompts', signal_at,
     payload) so other workers can detect "I should re-read templates" via
     cross-worker SQLite (P3-conc).
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest


@pytest.fixture
def fresh_db(tmp_path):
    from core.shared_store import init_schema

    db = tmp_path / "shared_state.db"
    init_schema(db)
    return db


@pytest.fixture
def templates_dir(tmp_path):
    """Build a real prompts dir with one minimal YAML template."""
    d = tmp_path / "prompts"
    d.mkdir()
    yaml_text = (
        "default_template: qa_default\n"
        "templates:\n"
        "  qa_default:\n"
        "    description: default qa\n"
        "    system: You are an assistant.\n"
        "    user: |\n"
        "      Question: {question}\n"
        "      Context: {context}\n"
        "      Answer:\n"
        "    variables: [context, question]\n"
        "  qa_alt:\n"
        "    description: alt qa\n"
        "    system: alt system\n"
        "    user: 'q={question}'\n"
        "    variables: [question]\n"
    )
    (d / "templates.yaml").write_text(yaml_text, encoding="utf-8")
    return d


class TestAtomicSwapNoEmptyWindow:
    def test_concurrent_reload_never_yields_empty_dict(self, templates_dir):
        """Reader threads hammering get_template() while reload() runs must
        never observe an empty templates dict (the old clear()→reload() path
        had a window where templates={} was visible)."""
        from core.prompt_manager import PromptManager, reset_prompt_manager

        reset_prompt_manager()
        pm = PromptManager(templates_dir=str(templates_dir))

        empty_observations = []
        stop = threading.Event()

        def reader():
            while not stop.is_set():
                names = list(pm.templates.keys())
                if len(names) == 0:
                    empty_observations.append(time.time())

        def reloader():
            for _ in range(20):
                pm.reload()
                time.sleep(0.001)

        readers = [threading.Thread(target=reader) for _ in range(4)]
        rl = threading.Thread(target=reloader)

        for r in readers:
            r.start()
        rl.start()

        rl.join(timeout=10)
        stop.set()
        for r in readers:
            r.join(timeout=2)

        assert not empty_observations, (
            f"Observed empty templates dict {len(empty_observations)} times — "
            "reload() must build new dict then swap reference, not clear-then-load"
        )

    def test_get_template_during_reload_never_returns_fallback(self, templates_dir):
        """A real template name must always resolve, even when reload() runs
        concurrently (no window where the named template is missing)."""
        from core.prompt_manager import PromptManager, reset_prompt_manager

        reset_prompt_manager()
        pm = PromptManager(templates_dir=str(templates_dir))

        fallback_hits = []
        stop = threading.Event()

        def reader():
            while not stop.is_set():
                t = pm.get_template("qa_default")
                if t.name == "fallback":
                    fallback_hits.append(time.time())

        def reloader():
            for _ in range(20):
                pm.reload()
                time.sleep(0.001)

        readers = [threading.Thread(target=reader) for _ in range(4)]
        rl = threading.Thread(target=reloader)

        for r in readers:
            r.start()
        rl.start()

        rl.join(timeout=10)
        stop.set()
        for r in readers:
            r.join(timeout=2)

        assert not fallback_hits, (
            f"get_template('qa_default') hit fallback {len(fallback_hits)} times "
            "during reload — atomic swap is broken"
        )


class TestReloadSignalsPropagation:
    def test_reload_writes_signal_row(self, templates_dir, fresh_db):
        """reload() must write a row into reload_signals so other workers can
        detect that prompts changed (P3-conc cross-worker propagation)."""
        from core.prompt_manager import PromptManager, reset_prompt_manager
        from core.shared_store import open_durable_connection

        reset_prompt_manager()
        pm = PromptManager(templates_dir=str(templates_dir), db_path=str(fresh_db))

        before = time.time()
        pm.reload()
        after = time.time()

        conn = open_durable_connection(fresh_db)
        try:
            row = conn.execute(
                "SELECT component, signal_at FROM reload_signals "
                "WHERE component=?",
                ("prompts",),
            ).fetchone()
        finally:
            conn.close()

        assert row is not None, "reload() must write reload_signals row"
        assert row[0] == "prompts"
        assert before <= row[1] <= after + 0.5

    def test_reload_signal_updates_on_repeat(self, templates_dir, fresh_db):
        """Calling reload() twice must update signal_at, not insert a new row
        (component is PRIMARY KEY)."""
        from core.prompt_manager import PromptManager, reset_prompt_manager
        from core.shared_store import open_durable_connection

        reset_prompt_manager()
        pm = PromptManager(templates_dir=str(templates_dir), db_path=str(fresh_db))

        pm.reload()
        time.sleep(0.05)
        t1 = time.time()
        pm.reload()

        conn = open_durable_connection(fresh_db)
        try:
            rows = conn.execute(
                "SELECT signal_at FROM reload_signals WHERE component=?",
                ("prompts",),
            ).fetchall()
        finally:
            conn.close()

        assert len(rows) == 1, "must update existing row, not insert duplicate"
        assert rows[0][0] >= t1 - 0.1, "signal_at must reflect latest reload"

    def test_no_db_path_skips_signal(self, templates_dir):
        """When constructed without db_path, reload() must still work but skip
        the signal write (legacy single-process mode)."""
        from core.prompt_manager import PromptManager, reset_prompt_manager

        reset_prompt_manager()
        pm = PromptManager(templates_dir=str(templates_dir))

        result = pm.reload()  # No raise, no DB needed
        assert result["status"] == "reloaded"

    def test_check_remote_reload_returns_signal_at(self, templates_dir, fresh_db):
        """A helper must let workers read the latest signal_at so they can
        decide whether their cache is stale."""
        from core.prompt_manager import PromptManager, reset_prompt_manager

        reset_prompt_manager()
        pm = PromptManager(templates_dir=str(templates_dir), db_path=str(fresh_db))
        assert pm.check_remote_reload_signal() is None  # No signal yet

        pm.reload()
        ts = pm.check_remote_reload_signal()
        assert ts is not None
        assert isinstance(ts, float)
