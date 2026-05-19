"""One-shot migration: backfill descriptor fields on existing KB metadata files.

Phase 1 of plans/260519-2145-kb-auto-routing/. Existing kb_metadata.json files
predate the descriptor schema, so their on-disk JSON does not include the new
fields. KBMetadata.from_dict already supplies safe defaults at read time, but
this script makes the defaults explicit on disk so admins can see at a glance
which KBs still need samples + go_live work.

Idempotent: re-running on a KB that already has descriptor fields leaves the
existing values untouched.

Run from repo root:
    python scripts/migrate-kb-add-descriptor-fields.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def _index_root() -> Path:
    """Resolve INDEX_DIR using the same precedence the runtime uses."""
    env = os.environ.get("INDEX_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[1] / "data" / "index"


_DESCRIPTOR_DEFAULTS = {
    "sample_queries": [],
    "tags": [],
    "descriptor_vector": None,
    "go_live": False,
    "last_descriptor_update": None,
}


def _migrate_one(metadata_path: Path) -> str:
    """Return one of: 'updated', 'skipped' (already has fields), 'invalid' (bad JSON)."""
    try:
        data = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        print(f"  ! {metadata_path}: invalid JSON ({e})", file=sys.stderr)
        return "invalid"

    missing = [k for k in _DESCRIPTOR_DEFAULTS if k not in data]
    if not missing:
        return "skipped"

    for k in missing:
        data[k] = _DESCRIPTOR_DEFAULTS[k]

    tmp = metadata_path.with_suffix(metadata_path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp.replace(metadata_path)
    return "updated"


def main() -> int:
    index_root = _index_root()
    if not index_root.exists():
        print(f"INDEX_DIR not found: {index_root}", file=sys.stderr)
        return 1

    metadata_paths = sorted(index_root.glob("*/kb_metadata.json"))
    if not metadata_paths:
        print(f"No kb_metadata.json files under {index_root}")
        return 0

    counts = {"updated": 0, "skipped": 0, "invalid": 0}
    for path in metadata_paths:
        kb_name = path.parent.name
        result = _migrate_one(path)
        counts[result] += 1
        print(f"  {result:8s}  {kb_name}")

    print(
        f"\nDone. updated={counts['updated']} "
        f"skipped={counts['skipped']} invalid={counts['invalid']}"
    )
    return 0 if counts["invalid"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
