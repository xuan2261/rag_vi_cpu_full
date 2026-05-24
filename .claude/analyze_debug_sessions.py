#!/usr/bin/env python3
"""Analyze all RAG debug sessions and extract key metrics."""
import json
import os
import sys
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")

DEBUG_DIR = Path(__file__).resolve().parent.parent / "debug"
OLD_DIR = DEBUG_DIR / "Old"

SESSION_FILES = {
    "today": [
        "debug_session_debug_1775611888141.json",  # 08:32
        "debug_session_debug_1775611961577.json",  # 08:33
        "debug_session_debug_1775612080426.json",  # 08:35
        "debug_session_debug_1775612166184.json",  # 08:36
        "debug_session_debug_1775612328463.json",  # 08:39
    ],
    "yesterday": [
        "debug_session_debug_1775552524958.json",  # 16:02
        "debug_session_debug_1775553827479.json",  # 16:23
        "debug_session_debug_1775557513107.json",  # 17:25
        "debug_session_debug_1775558263320.json",  # 17:38
        "debug_session_debug_1775558418751.json",  # 17:40
        "debug_session_debug_1775558499241.json",  # 17:42
        "debug_session_debug_1775559021006.json",  # 17:50
    ],
    "old": [
        "debug_session_debug_1775530187640.json",
        "debug_session_debug_1775530430280.json",
        "debug_session_debug_1775545410070.json",
        "debug_session_debug_1775545549517.json",
        "debug_session_debug_1775545683796.json",
    ],
}


def load_session(filepath):
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        return {"error": str(e)}


def extract_breakpoint(session, name):
    """Extract first breakpoint matching name from session breakpoints list."""
    breakpoints = session.get("breakpoints", [])
    for bp in breakpoints:
        if bp.get("name") == name:
            return bp
    return None


def extract_all_breakpoints(session, name):
    """Extract all breakpoints matching name."""
    breakpoints = session.get("breakpoints", [])
    return [bp for bp in session.get("breakpoints", []) if bp.get("name") == name]


def analyze_session(filepath, label, group):
    data = load_session(filepath)
    if "error" in data:
        return {"file": filepath.name, "error": data["error"], "group": group, "label": label}

    result = {
        "file": filepath.name,
        "group": group,
        "label": label,
        "session_id": data.get("session_id", "?"),
    }

    # Extract all breakpoint names to understand structure
    all_bp_names = list({bp.get("name") for bp in data.get("breakpoints", [])})
    result["breakpoint_names"] = all_bp_names

    # ---- request_start ----
    bp_start = extract_breakpoint(data, "request_start")
    if bp_start:
        result["question"] = bp_start.get("question", "")
        result["kb"] = bp_start.get("kb", "")
        result["mode"] = bp_start.get("mode", "")
    else:
        # Try top-level
        result["question"] = data.get("question", "")
        result["kb"] = data.get("kb", "")

    # ---- hybrid_search ----
    bp_search = extract_breakpoint(data, "hybrid_search_complete") or extract_breakpoint(data, "hybrid_search")
    if bp_search:
        result["chunks_retrieved"] = bp_search.get("total_results", bp_search.get("results_count", 0))
        result["search_time"] = bp_search.get("execution_time", 0)
        result["bm25_hits"] = bp_search.get("bm25_results", 0)
        result["faiss_hits"] = bp_search.get("faiss_results", 0)

    # ---- reranking ----
    bp_rerank = extract_breakpoint(data, "reranking_complete") or extract_breakpoint(data, "reranking")
    if bp_rerank:
        result["reranked_count"] = bp_rerank.get("reranked_count", bp_rerank.get("results_count", 0))
        result["rerank_time"] = bp_rerank.get("execution_time", 0)
        scores = bp_rerank.get("top_scores", bp_rerank.get("scores", []))
        if scores:
            result["top_rerank_scores"] = scores[:5]
            result["top_score"] = scores[0] if scores else 0
        # Try passages structure
        passages = bp_rerank.get("passages", [])
        if passages:
            scores_from_passages = [p.get("score", p.get("rerank_score", 0)) for p in passages[:5]]
            result["top_rerank_scores"] = scores_from_passages
            result["top_score"] = scores_from_passages[0] if scores_from_passages else 0
            result["reranked_count"] = len(passages)

    # ---- score_gap / dedup ----
    bp_gap = extract_breakpoint(data, "score_gap_filter") or extract_breakpoint(data, "score_gap")
    if bp_gap:
        result["after_gap_filter"] = bp_gap.get("kept_count", bp_gap.get("passages_kept", 0))
        result["gap_threshold"] = bp_gap.get("threshold", bp_gap.get("score_gap_threshold", 0))

    # ---- context_formatting ----
    bp_ctx = (
        extract_breakpoint(data, "context_formatting_complete")
        or extract_breakpoint(data, "context_formatting")
        or extract_breakpoint(data, "format_context")
    )
    if bp_ctx:
        result["context_length"] = bp_ctx.get("context_length", bp_ctx.get("total_chars", 0))
        result["passages_in_context"] = bp_ctx.get("passages_count", bp_ctx.get("passages_included", 0))
        result["context_tokens"] = bp_ctx.get("context_tokens", bp_ctx.get("estimated_tokens", 0))

    # ---- llm_generation ----
    bp_llm = extract_breakpoint(data, "llm_generation_complete") or extract_breakpoint(data, "llm_generation")
    if bp_llm:
        result["prompt_length"] = bp_llm.get("prompt_length", bp_llm.get("prompt_chars", 0))
        result["gen_time"] = bp_llm.get("execution_time", bp_llm.get("generation_time", 0))
        result["tokens_generated"] = bp_llm.get("tokens_generated", bp_llm.get("output_tokens", 0))
        result["tokens_per_second"] = bp_llm.get("tokens_per_second", 0)
        result["answer_length"] = bp_llm.get("answer_length", bp_llm.get("answer_chars", 0))
        result["prompt_tokens"] = bp_llm.get("prompt_tokens", bp_llm.get("input_tokens", 0))

    # ---- response_complete ----
    bp_resp = extract_breakpoint(data, "response_complete") or extract_breakpoint(data, "response_sent")
    if bp_resp:
        result["total_time"] = bp_resp.get("total_time", bp_resp.get("execution_time", 0))
        answer = bp_resp.get("answer", bp_resp.get("answer_preview", ""))
        result["answer_preview"] = answer[:500] if answer else ""

    # Compute template overhead
    if result.get("prompt_length") and result.get("context_length"):
        result["template_overhead"] = result["prompt_length"] - result["context_length"]

    return result


def print_session(s, idx):
    print(f"\n{'='*80}")
    print(f"[{idx}] {s['group'].upper()} | {s['label']} | {s['file']}")
    print(f"{'='*80}")
    if "error" in s:
        print(f"  ERROR: {s['error']}")
        return

    print(f"  Question: {s.get('question', 'N/A')[:120]}")
    print(f"  KB: {s.get('kb', 'N/A')} | Mode: {s.get('mode', 'N/A')}")
    print(f"  Breakpoints found: {s.get('breakpoint_names', [])}")
    print(f"  --- Retrieval ---")
    print(f"  Chunks retrieved: {s.get('chunks_retrieved', 'N/A')}")
    print(f"  FAISS: {s.get('faiss_hits', 'N/A')} | BM25: {s.get('bm25_hits', 'N/A')}")
    print(f"  Reranked: {s.get('reranked_count', 'N/A')}")
    print(f"  Top rerank scores: {s.get('top_rerank_scores', 'N/A')}")
    print(f"  After gap filter: {s.get('after_gap_filter', 'N/A')}")
    print(f"  --- Context ---")
    print(f"  Context length: {s.get('context_length', 'N/A')} chars | Tokens: {s.get('context_tokens', 'N/A')}")
    print(f"  Passages in context: {s.get('passages_in_context', 'N/A')}")
    print(f"  --- LLM ---")
    print(f"  Prompt length: {s.get('prompt_length', 'N/A')} chars | Template overhead: {s.get('template_overhead', 'N/A')}")
    print(f"  Prompt tokens: {s.get('prompt_tokens', 'N/A')} | Generated: {s.get('tokens_generated', 'N/A')} tokens")
    print(f"  Gen time: {s.get('gen_time', 'N/A'):.1f}s | TPS: {s.get('tokens_per_second', 'N/A'):.2f}" if s.get('gen_time') else f"  Gen time: N/A")
    print(f"  Answer length: {s.get('answer_length', 'N/A')} chars")
    print(f"  Total time: {s.get('total_time', 'N/A')}")
    print(f"  --- Answer Preview ---")
    print(f"  {s.get('answer_preview', 'N/A')[:400]}")


def main():
    sessions = []
    idx = 1

    for group, files in SESSION_FILES.items():
        base = OLD_DIR if group == "old" else DEBUG_DIR
        for fname in files:
            fpath = base / fname
            label = fname.replace("debug_session_debug_", "").replace(".json", "")
            if fpath.exists():
                s = analyze_session(fpath, label, group)
                sessions.append(s)
                print_session(s, idx)
                idx += 1
            else:
                print(f"\n[{idx}] MISSING: {fpath}")
                idx += 1

    # Print raw JSON for first session to understand structure
    print("\n\n" + "="*80)
    print("RAW STRUCTURE SAMPLE (first session):")
    print("="*80)
    first_file = DEBUG_DIR / SESSION_FILES["yesterday"][0]
    raw = load_session(first_file)
    print(f"Top keys: {list(raw.keys())}")
    bps = raw.get("breakpoints", [])
    print(f"Breakpoints count: {len(bps)}")
    for bp in bps[:3]:
        print(f"\n  BP name={bp.get('name')} keys={list(bp.keys())[:15]}")
        # Print snippet of data
        for k, v in bp.items():
            if k not in ("name",):
                vstr = str(v)[:200]
                print(f"    {k}: {vstr}")

    return sessions


if __name__ == "__main__":
    main()
