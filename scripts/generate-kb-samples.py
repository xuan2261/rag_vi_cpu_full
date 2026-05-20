"""Generate candidate sample queries for one KB using the local app LLM."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.kb_sample_generator import generate_sample_queries  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate KB sample queries")
    parser.add_argument("--kb", required=True, help="Knowledge base name")
    parser.add_argument("--n", type=int, default=15, help="Number of candidates")
    args = parser.parse_args()

    from index_and_run import _current_llm_path, kb_manager, load_docs_for_kb, load_llm

    if kb_manager is None:
        raise RuntimeError("KB Manager not initialized")
    descriptor = kb_manager.get_descriptor(args.kb) or {}
    kb_info = kb_manager.get_kb_info(args.kb) or {}
    metadata = kb_info.get("metadata", {})
    llm = load_llm(_current_llm_path)

    result = generate_sample_queries(
        kb_name=args.kb,
        kb_display_name=metadata.get("display_name", args.kb),
        docs=load_docs_for_kb(args.kb),
        llm=llm,
        existing_samples=descriptor.get("sample_queries", []),
        n=args.n,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
