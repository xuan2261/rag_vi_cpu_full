from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib import error, request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.rag_eval import filter_cases, load_catalog, run_retrieval_eval, write_reports


DEFAULT_CATALOG = ROOT / "tests" / "_golden" / "rag_accuracy" / "catalog.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run offline RAG accuracy evaluation")
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    parser.add_argument("--mode", choices=["retrieval", "answer", "both"], default="retrieval")
    parser.add_argument("--tag", action="append", default=[])
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--kb", default="")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--output-dir", default="plans/reports")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8000")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--delay", type=float, default=0.0)
    parser.add_argument("--max-retries", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    catalog = load_catalog(Path(args.catalog))
    cases = filter_cases(catalog, tags=args.tag, case_ids=args.case_id, kb=args.kb or None)

    if not cases:
        print("No cases selected.")
        return 2

    if args.dry_run:
        print(f"Selected {len(cases)} case(s). No report written.")
        return 0

    if args.mode == "retrieval":
        results = run_retrieval_eval(cases, retrieve=lambda case: retrieve_case(case, args.top_k))
    elif args.mode == "answer":
        results = run_retrieval_eval(
            cases,
            retrieve=lambda case: answer_case(
                case, args.endpoint, args.timeout, args.max_retries
            ),
            delay_seconds=args.delay,
        )
    else:
        results = run_retrieval_eval(
            cases,
            retrieve=lambda case: retrieve_case(case, args.top_k)
            + answer_case(case, args.endpoint, args.timeout, args.max_retries),
            delay_seconds=args.delay,
        )
    timestamp = datetime.now().strftime("%y%m%d-%H%M%S")
    json_path, md_path = write_reports(results, Path(args.output_dir), timestamp)
    print(json_path)
    print(md_path)
    return 1 if any(result["error"] for result in results) else 0


def retrieve_case(case: dict, top_k: int) -> list[dict]:
    from index_and_run import load_emb, load_index
    from core.pipeline_executor import hybrid_search, rerank_passages

    index, chunks, bm25 = load_index(case["kb"])
    emb_model = load_emb()
    candidates = hybrid_search(
        case["question"],
        index,
        bm25,
        chunks,
        emb_model,
        top_k=max(top_k * 3, top_k),
    )
    return rerank_passages(case["question"], candidates, top_k=top_k)


def answer_case(
    case: dict,
    endpoint: str,
    timeout: int,
    max_retries: int = 0,
) -> list[dict]:
    payload = json.dumps(
        {
            "question": case["question"],
            "kb": case["kb"],
            "top_k": 5,
            "use_hybrid": True,
            "use_reranker": True,
            "force_vietnamese": True,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    data = _post_ask(endpoint, payload, timeout, max_retries)

    answer = data.get("answer", "")
    citations = data.get("citations", [])
    retry = data.get("retrieval_retry", {})
    expansion = data.get("query_expansion", {})
    validation = data.get("validation", {})
    return [
        {
            "text": answer,
            "meta": {
                "source": citation.get("source", ""),
                "article": citation.get("article", ""),
                "title": citation.get("title", ""),
                "_retrieval_retry": retry,
                "_query_expansion": expansion,
                "_validation": validation,
            },
        }
        for citation in citations
    ] or [{
        "text": answer,
        "meta": {
            "_retrieval_retry": retry,
            "_query_expansion": expansion,
            "_validation": validation,
        },
    }]


def _post_ask(endpoint: str, payload: bytes, timeout: int, max_retries: int) -> dict:
    attempts = max(1, max_retries + 1)
    for attempt in range(attempts):
        req = request.Request(
            f"{endpoint.rstrip('/')}/ask",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            if exc.code != 503 or attempt >= attempts - 1:
                raise
            time.sleep(min(30.0, 5.0 * (attempt + 1)))
    raise RuntimeError("unreachable retry loop")


if __name__ == "__main__":
    raise SystemExit(main())
