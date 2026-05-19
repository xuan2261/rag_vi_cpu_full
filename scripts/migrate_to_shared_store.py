"""Migration: legacy on-disk JSON to SQLite shared_state.db (Phase 03 Cycle 11)."""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Dict, Union

logger = logging.getLogger(__name__)

PathLike = Union[str, os.PathLike]

LEGACY_FILES = ("app_config.json",)


def _timestamp_suffix() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def _load_legacy(path: Path) -> Dict[str, object]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise ValueError(f"failed to read {path}: {e}") from e
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"corrupted JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise ValueError(f"{path} top-level is not a JSON object")
    return data


def _archive(path: Path) -> Path:
    suffix = _timestamp_suffix()
    dest = path.with_name(f"{path.name}.bak.{suffix}")
    shutil.move(str(path), str(dest))
    return dest


def run_migration(data_dir: PathLike) -> Dict[str, int]:
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    pending = []
    for name in LEGACY_FILES:
        p = data_dir / name
        if p.exists():
            pending.append((p, _load_legacy(p)))

    db_path = data_dir / "shared_state.db"
    counts = {"app_config_imported": 0}

    if not pending:
        return counts

    from core.shared_store import init_schema
    from core.app_config_store import set_config_atomic

    init_schema(db_path)

    for legacy_path, payload in pending:
        if legacy_path.name == "app_config.json":
            for k, v in payload.items():
                set_config_atomic(
                    str(db_path), str(k),
                    v if isinstance(v, str) else json.dumps(v),
                )
                counts["app_config_imported"] += 1
            _archive(legacy_path)

    return counts


def assert_migrated(data_dir: PathLike, db_path: PathLike) -> None:
    data_dir = Path(data_dir)
    db_path = Path(db_path)
    legacy_present = any((data_dir / name).exists() for name in LEGACY_FILES)
    if not legacy_present:
        return

    if not db_path.exists():
        raise RuntimeError(
            f"legacy {LEGACY_FILES} present but no shared_state.db — "
            "run scripts/migrate_to_shared_store.py first"
        )

    from core.shared_store import open_durable_connection

    conn = open_durable_connection(db_path)
    try:
        row = conn.execute("SELECT COUNT(*) FROM app_config").fetchone()
    finally:
        conn.close()

    if row[0] == 0:
        raise RuntimeError(
            "legacy app_config.json present but app_config table is empty — "
            "run scripts/migrate_to_shared_store.py first"
        )


def purge_stale_archives(
    data_dir: PathLike, *, max_age_days: int = 30
) -> list:
    """Delete `*.bak.*` archive files older than ``max_age_days``.

    Returns the list of deleted filenames. Used by ops to keep the rollback
    archive directory bounded.
    """
    data_dir = Path(data_dir)
    if not data_dir.exists() or max_age_days <= 0:
        return []
    cutoff = time.time() - max_age_days * 86400
    deleted = []
    for p in data_dir.iterdir():
        if ".bak." not in p.name:
            continue
        try:
            mtime = p.stat().st_mtime
        except OSError:
            continue
        if mtime < cutoff:
            try:
                p.unlink()
                deleted.append(p.name)
            except OSError:
                logger.warning("could not delete stale archive %s", p)
    return deleted


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", nargs="?", default="data")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    counts = run_migration(args.data_dir)
    print(f"migration complete: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
