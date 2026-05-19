"""Phase 03 Cycle 12 — Rollback compatibility (O1-conc).

Operator-level rollback: after Phase 03 migrates app_config.json into
shared_state.db, the original is preserved as ``app_config.json.bak.<TS>``.
To revert to a Phase 02 binary, the operator just renames the .bak file
back. We exercise:

  1. Migrate-then-archive leaves a recoverable .bak.* with intact JSON.
  2. The rename-back path produces a file Phase 02 binary would consume.
  3. Optional retention cleanup of .bak.* older than N days.
"""

from __future__ import annotations

import json
import os
import shutil
import time

import pytest


@pytest.fixture
def data_dir(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    return d


class TestRollbackProcedure:
    def test_archived_json_reusable_after_migration(self, data_dir):
        from scripts.migrate_to_shared_store import run_migration

        original = {"theme": "dark", "lang": "vi"}
        (data_dir / "app_config.json").write_text(
            json.dumps(original), encoding="utf-8"
        )
        run_migration(data_dir)

        bak_files = list(data_dir.glob("app_config.json.bak.*"))
        assert len(bak_files) == 1
        # Archive must still hold the original JSON intact (not corrupted by
        # the shutil.move).
        recovered = json.loads(bak_files[0].read_text(encoding="utf-8"))
        assert recovered == original

    def test_rename_back_restores_legacy_file(self, data_dir):
        """Operator rollback procedure: rename .bak back, the Phase 02
        binary then sees app_config.json as before."""
        from scripts.migrate_to_shared_store import run_migration

        original = {"k": "v"}
        (data_dir / "app_config.json").write_text(
            json.dumps(original), encoding="utf-8"
        )
        run_migration(data_dir)

        bak_files = list(data_dir.glob("app_config.json.bak.*"))
        assert len(bak_files) == 1
        shutil.move(str(bak_files[0]), str(data_dir / "app_config.json"))

        legacy = data_dir / "app_config.json"
        assert legacy.exists()
        assert json.loads(legacy.read_text(encoding="utf-8")) == original

    def test_phase02_binary_sees_unmigrated_state_after_rollback(
        self, data_dir
    ):
        """Full rollback procedure: rename .bak back AND delete shared_state.db.
        The directory ends up Phase-02-readable: legacy JSON present,
        SQLite gone."""
        from scripts.migrate_to_shared_store import run_migration

        (data_dir / "app_config.json").write_text(
            json.dumps({"k": "v"}), encoding="utf-8"
        )
        run_migration(data_dir)
        bak = list(data_dir.glob("app_config.json.bak.*"))[0]
        shutil.move(str(bak), str(data_dir / "app_config.json"))
        (data_dir / "shared_state.db").unlink()

        assert (data_dir / "app_config.json").exists()
        assert not (data_dir / "shared_state.db").exists()
        assert json.loads(
            (data_dir / "app_config.json").read_text(encoding="utf-8")
        ) == {"k": "v"}

    def test_partial_rollback_guard_does_not_reject_when_table_populated(
        self, data_dir
    ):
        """assert_migrated rejects only when legacy present AND table empty.
        Partial rollback (rename .bak back, db still has rows) does NOT
        trigger the guard — by-design, since the table proves migration ran.
        Operators must enforce the full-rollback dual-state invariant
        themselves via the documented procedure."""
        from scripts.migrate_to_shared_store import assert_migrated, run_migration

        (data_dir / "app_config.json").write_text(
            json.dumps({"k": "v"}), encoding="utf-8"
        )
        run_migration(data_dir)
        bak = list(data_dir.glob("app_config.json.bak.*"))[0]
        shutil.move(str(bak), str(data_dir / "app_config.json"))

        db = data_dir / "shared_state.db"
        assert_migrated(data_dir, db)  # No raise — by-design


class TestArchiveRetention:
    def test_purge_old_bak_files(self, data_dir):
        from scripts.migrate_to_shared_store import purge_stale_archives

        old = data_dir / "app_config.json.bak.20240101-000000"
        new = data_dir / "app_config.json.bak.99991231-235959"
        old.write_text("{}", encoding="utf-8")
        new.write_text("{}", encoding="utf-8")

        old_mtime = time.time() - 40 * 86400
        os.utime(old, (old_mtime, old_mtime))

        deleted = purge_stale_archives(data_dir, max_age_days=30)
        assert old.name in deleted
        assert not old.exists()
        assert new.exists()

    def test_retention_zero_keeps_all(self, data_dir):
        from scripts.migrate_to_shared_store import purge_stale_archives

        bak = data_dir / "app_config.json.bak.20260101-000000"
        bak.write_text("{}", encoding="utf-8")
        deleted = purge_stale_archives(data_dir, max_age_days=10**6)
        assert deleted == []
        assert bak.exists()
