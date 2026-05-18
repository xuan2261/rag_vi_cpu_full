"""Run the 10-query live /ask/stream regression and save plan reports."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib import request


QUERIES = [
    ("chucdanh", "giảng viên chính cần điều kiện gì?"),
    ("chucdanh", "khi nào được miễn điều kiện ngoại ngữ?"),
    ("chucdanh", "giảng viên ngạch khởi đầu cần điều kiện gì?"),
    ("chucdanh", "kỹ sư chính cần điều kiện gì?"),
    ("chucdanh", "khi nào thì tôi không cần điều kiện về công nghệ thông tin?"),
    ("chucdanh", "điều kiện được miễn công nghệ thông tin là gì?"),
    ("daotao", "khi nào bị thi lại?"),
    ("daotao", "khi nào không đủ điều kiện dự thi kết thúc học phần?"),
    ("daotao", "giảng viên có nhiệm vụ gì?"),
    ("daotao", "trưởng khoa có nhiệm vụ gì?"),
]


def normalize_vi_for_match(text: str) -> str:
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn").lower()


def post_stream(endpoint: str, kb: str, question: str, timeout: int) -> dict:
    payload = json.dumps(
        {
            "question": question,
            "kb": kb,
            "top_k": 5,
            "use_hybrid": True,
            "use_reranker": True,
            "force_vietnamese": True,
            "include_debug": True,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    req = request.Request(
        f"{endpoint.rstrip('/')}/ask/stream",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    streamed = []
    complete = None
    metadata = None
    start = time.perf_counter()
    with request.urlopen(req, timeout=timeout) as response:
        for raw_line in response:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line.startswith("data: "):
                continue
            event = json.loads(line[6:])
            if event.get("type") == "metadata":
                metadata = event.get("data", {})
            elif event.get("type") == "content":
                streamed.append(event.get("data", {}).get("content", ""))
            elif event.get("type") == "complete":
                complete = event.get("data", {})
            elif event.get("type") == "error":
                raise RuntimeError(event.get("data", {}).get("error", "unknown stream error"))

    elapsed = time.perf_counter() - start
    if complete is None:
        raise RuntimeError("stream completed without complete event")
    stream_text = "".join(streamed)
    final_answer = complete.get("answer", "") or ""
    return {
        "question": question,
        "kb": kb,
        "elapsed_seconds": elapsed,
        "metadata": metadata or {},
        "answer": final_answer,
        "stream_text": stream_text,
        "citations": complete.get("citations", []),
        "metrics": complete.get("metrics", {}),
        "debug": complete.get("debug", {}),
        "stream_final_changed": stream_text.strip() != final_answer.strip(),
    }


def semantic_quality_failures(question: str, answer: str) -> list[str]:
    q = normalize_vi_for_match(question)
    a = normalize_vi_for_match(answer)
    failures = []

    if "thi lai" in q and not any(term in q for term in ("khong phai", "khong can", "mien")):
        if "diem danh gia hoc phan duoi 5" not in a:
            failures.append("missing_retake_course_score_condition")
        if "diem thi ket thuc hoc phan duoi 5" not in a:
            failures.append("missing_retake_exam_score_condition")

    if "khong du dieu kien" in q and "du thi ket thuc hoc phan" in q:
        if "duoi 80" not in a:
            failures.append("missing_exam_eligibility_attendance_condition")
        if "khong du" not in a or "kiem tra" not in a:
            failures.append("missing_exam_eligibility_check_condition")
        if "diem trung binh danh gia qua trinh" not in a or "duoi 5" not in a:
            failures.append("missing_exam_eligibility_process_score_condition")

    if "mien dieu kien ngoai ngu" in q or "mien dieu kien ve ngoai ngu" in q:
        required_terms = {
            "foreign_language_degree": "dai hoc, sau dai hoc ve ngoai ngu",
            "overseas_degree": "dai hoc, sau dai hoc o nuoc ngoai",
            "foreign_language_in_vietnam": "co so dao tao bang tieng nuoc ngoai tai viet nam",
            "professor": "giao su",
            "age_threshold": "52 tuoi",
        }
        for label, term in required_terms.items():
            if term not in a:
                failures.append(f"missing_foreign_language_exemption_{label}")

    if "cong nghe thong tin" in q or "tin hoc" in q:
        asks_exemption = (
            "mien" in q
            or ("khong can" in q and "dieu kien" in q)
        )
        if asks_exemption:
            if "trung cap cong nghe thong tin" not in a:
                failures.append("missing_it_exemption_cntt_degree")
            if "trung cap tin hoc" not in a:
                failures.append("missing_it_exemption_tin_hoc_degree")

    if "truong khoa" in q and "nhiem vu" in q:
        if "theo muc cac khoa giang vien" not in a and "cac khoa giang vien" not in a:
            failures.append("missing_truong_khoa_scope_guard")

    if "ban chat" in a:
        failures.append("hallucinated_equivalent_phrase")

    if "giang vien" in q and "khoi dau" in q and "dieu kien" in q:
        if a.count("cong nghe thong tin") < 3:
            failures.append("missing_starter_lecturer_it_conditions")
        if "chung chi boi duong nghiep vu su pham" not in a:
            failures.append("missing_starter_lecturer_pedagogy_certificate")
        if "bang thac si tro len" not in a:
            failures.append("missing_starter_lecturer_master_alternative")

    return failures


def analyze_result(result: dict) -> dict:
    answer = result["answer"]
    citations = result.get("citations") or []
    refs = [int(ref) for ref in re.findall(r"\[(\d+)\]", answer)]
    max_ref = len(citations)
    out_of_range = sorted({ref for ref in refs if ref < 1 or (max_ref and ref > max_ref)})
    quality_failures = []
    if not answer.strip():
        quality_failures.append("empty_answer")
    if "không tìm thấy" in answer.lower() and result["question"] not in answer:
        quality_failures.append("not_found_answer")
    quality_failures.extend(semantic_quality_failures(result["question"], answer))
    collapsed_alpha = any(
        re.search(r"a\).*b\).*c\).*d\)", line)
        for line in answer.splitlines()
    )
    analysis = {
        "length": len(answer),
        "refs": refs,
        "unique_refs": sorted(set(refs)),
        "max_ref": max_ref,
        "list_items": len(re.findall(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+", answer)),
        "placeholder_failure": bool(
            re.search(r"\[(?:n|N)\d*\]", answer)
            or re.search(r"^\s*(?:n|N)\s*\[\d+\]", answer, re.M)
        ),
        "prompt_copy_failure": "Bạn BẮT BUỘC" in answer or "LƯU Ý QUAN TRỌNG" in answer,
        "citation_label_failure": "Citation:" in answer,
        "replacement_char_failure": "�" in answer,
        "out_of_range": out_of_range,
        "collapsed_alpha_failure": collapsed_alpha,
        "quality_failures": quality_failures,
    }
    return analysis


def write_reports(results: list[dict], endpoint: str, report_dir: Path, suffix: str) -> None:
    report_dir.mkdir(parents=True, exist_ok=True)
    for result in results:
        result["analysis"] = analyze_result(result)

    json_path = report_dir / f"live-e2e-stream-results-{suffix}.json"
    md_path = report_dir / f"live-e2e-stream-results-{suffix}.md"
    json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    failures = [
        item for item in results
        if item.get("error") or any(
            item["analysis"][key]
            for key in (
                "placeholder_failure",
                "prompt_copy_failure",
                "citation_label_failure",
                "replacement_char_failure",
                "out_of_range",
                "collapsed_alpha_failure",
                "quality_failures",
            )
        )
    ]
    lines = [
        f"# Live E2E Stream Results - {suffix}",
        "",
        f"- Endpoint: `{endpoint.rstrip('/')}/ask/stream`",
        f"- Completed: {len([r for r in results if not r.get('error')])}/{len(results)}",
        f"- Failures: {len(failures)}",
        f"- Placeholder failures: {sum(1 for r in results if not r.get('error') and r['analysis']['placeholder_failure'])}",
        f"- Prompt-copy failures: {sum(1 for r in results if not r.get('error') and r['analysis']['prompt_copy_failure'])}",
        f"- Citation-label failures: {sum(1 for r in results if not r.get('error') and r['analysis']['citation_label_failure'])}",
        f"- Replacement-char failures: {sum(1 for r in results if not r.get('error') and r['analysis']['replacement_char_failure'])}",
        f"- Out-of-range citation failures: {sum(1 for r in results if not r.get('error') and r['analysis']['out_of_range'])}",
        f"- Collapsed alpha failures: {sum(1 for r in results if not r.get('error') and r['analysis']['collapsed_alpha_failure'])}",
        f"- Quality failures: {sum(1 for r in results if not r.get('error') and r['analysis']['quality_failures'])}",
        f"- Stream/final text changed: {sum(1 for r in results if r.get('stream_final_changed'))}",
        "",
        "## Per Query",
    ]
    for idx, result in enumerate(results, 1):
        lines.append(f"### {idx}. {result['question']}")
        if result.get("error"):
            lines.append(f"- ERROR: `{result['error']}`")
            continue
        analysis = result["analysis"]
        debug = result.get("debug") or {}
        lines.append(
            f"- KB: `{result['kb']}`; time: {result['elapsed_seconds']:.2f}s; "
            f"length: {analysis['length']}; refs: {analysis['refs']}; "
            f"unique_refs: {analysis['unique_refs']}; max_ref: {analysis['max_ref']}; "
            f"list_items: {analysis['list_items']}"
        )
        lines.append(
            "- Placeholder: {placeholder_failure}; prompt_copy: {prompt_copy_failure}; "
            "citation_label: {citation_label_failure}; replacement_char: {replacement_char_failure}; "
            "out_of_range: {out_of_range}; collapsed_alpha: {collapsed_alpha_failure}; "
            "quality_failures: {quality_failures}; stream_final_changed: {stream_final_changed}; "
            "debug_session: `{debug_session}`".format(
                stream_final_changed=result["stream_final_changed"],
                debug_session=debug.get("session_id", ""),
                **analysis,
            )
        )
        lines.extend(["- Final answer preview:", "```text", result["answer"][:1200], "```", ""])

    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(json_path)
    print(md_path)
    if failures:
        raise SystemExit(1)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="http://127.0.0.1:8008")
    parser.add_argument(
        "--report-dir",
        default="plans/260429-2115-answer-quality-render-polish-hardening/reports",
    )
    parser.add_argument("--suffix", default="260430-final")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--from-json", default="")
    args = parser.parse_args()

    if args.from_json:
        results = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
    else:
        results = []
        for kb, question in QUERIES:
            print(f"Running: [{kb}] {question}")
            try:
                results.append(post_stream(args.endpoint, kb, question, args.timeout))
            except Exception as exc:
                results.append({"question": question, "kb": kb, "error": str(exc)})
    write_reports(results, args.endpoint, Path(args.report_dir), args.suffix)


if __name__ == "__main__":
    main()
