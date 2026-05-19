"""Phase 03 Cycle 11 — Migration script idempotency + archive policy.

scripts/migrate_to_shared_store.py reads legacy on-disk state (e.g.
``data/app_config.json``) and writes it into the SQLite ``app_config``
table. Re-running the script must be a no-op, originals must be archived
with a timestamp suffix, and corrupted input must abort cleanly with no
partial DB rows.
"""

from __future__ import annotations

import json
import re

import pytest


@pytest.fixture
def data_dir(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    return d


class TestIdempotent:
    def test_run_twice_no_op(self, data_dir):
        from scripts.migrate_to_shared_store import run_migration
        from core.app_config_store import get_config

        cfg_path = data_dir / "app_config.json"
        cfg_path.write_text(
            json.dumps({"theme": "dark", "lang": "vi"}), encoding="utf-8"
        )

        result1 = run_migration(data_dir)
        assert result1["app_config_imported"] >= 2

        # Second run: cfg file is now archived; nothing to import
        result2 = run_migration(data_dir)
        assert result2["app_config_imported"] == 0

        db_path = data_dir / "shared_state.db"
        assert get_config(str(db_path), "theme") == "dark"
        assert get_config(str(db_path), "lang") == "vi"

    def test_archives_with_timestamp(self, data_dir):
        from scripts.migrate_to_shared_store import run_migration

        cfg_path = data_dir / "app_config.json"
        cfg_path.write_text(json.dumps({"k": "v"}), encoding="utf-8")
        run_migration(data_dir)

        # Original file removed; .bak with timestamp present
        assert not cfg_path.exists()
        bak_files = list(data_dir.glob("app_config.json.bak.*"))
        assert len(bak_files) == 1, (
            f"expected one timestamped backup, got {[f.name for f in bak_files]}"
        )
        # Timestamp suffix is YYYYMMDD-HHMMSS or similar
        assert re.search(r"\.bak\.\d{8}", bak_files[0].name), (
            f"bak filename missing date suffix: {bak_files[0].name}"
        )


class TestPartialFailure:
    def test_corrupted_json_aborts_clean(self, data_dir):
        from scripts.migrate_to_shared_store import run_migration

        (data_dir / "app_config.json").write_text("{malformed", encoding="utf-8")
        with pytest.raises(ValueError, match=r"(?i)json|corrupt|malformed"):
            run_migration(data_dir)

        # Either no DB created, or DB has zero app_config rows
        db = data_dir / "shared_state.db"
        if db.exists():
            from core.shared_store import open_durable_connection

            conn = open_durable_connection(db)
            try:
                rows = conn.execute(
                    "SELECT COUNT(*) FROM app_config"
                ).fetchone()[0]
            finally:
                conn.close()
            assert rows == 0, "corrupted input must not leave partial rows"

    def test_no_legacy_file_is_no_op(self, data_dir):
        from scripts.migrate_to_shared_store import run_migration

        result = run_migration(data_dir)
        assert result["app_config_imported"] == 0


class TestEntrypointGuard:
    def test_app_refuses_when_legacy_unmigrated(self, tmp_path, monkeypatch):
        """If app_config.json exists but app_config table is empty, the
        guard must reject startup with a clear error."""
        (tmp_path / "app_config.json").write_text(
            json.dumps({"foo": "bar"}), encoding="utf-8"
        )
        from core.shared_store import init_schema

        db_path = tmp_path / "shared_state.db"
        init_schema(db_path)  # Empty app_config table

        from scripts.migrate_to_shared_store import assert_migrated

        with pytest.raises(RuntimeError, match=r"(?i)migrat"):
            assert_migrated(tmp_path, db_path)

    def test_passes_when_no_legacy_file(self, tmp_path):
        from core.shared_store import init_schema
        from scripts.migrate_to_shared_store import assert_migrated

        db_path = tmp_path / "shared_state.db"
        init_schema(db_path)
        assert_migrated(tmp_path, db_path)  # No raise

    def test_passes_when_legacy_archived(self, tmp_path):
        """If only a .bak.* archive exists (legacy file already migrated),
        the guard must accept startup."""
        (tmp_path / "app_config.json.bak.20260518-2003").write_text(
            "{}", encoding="utf-8"
        )
        from core.shared_store import init_schema
        from scripts.migrate_to_shared_store import assert_migrated

        db_path = tmp_path / "shared_state.db"
        init_schema(db_path)
        assert_migrated(tmp_path, db_path)
