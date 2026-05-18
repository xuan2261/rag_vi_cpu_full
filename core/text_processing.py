"""
=============================================================================
                    CORE TEXT PROCESSING MODULE
                    RAG Vietnamese System - Học viện Hải quân
=============================================================================

Text processing functions for normalization, tokenization, and cleaning.
These functions are stateless and can be safely imported anywhere.
"""

import re
import unicodedata
from typing import List, Optional


def normalize_text(t: str) -> str:
    """
    Chuẩn hóa văn bản: loại bỏ khoảng trắng thừa, ký tự đặc biệt

    Args:
        t (str): Văn bản cần chuẩn hóa

    Returns:
        str: Văn bản đã được chuẩn hóa
    """
    if not t:
        return ""
    t = t.replace("\u00a0", " ").strip()  # Thay thế non-breaking space
    t = re.sub(r"\s+", " ", t)  # Gộp nhiều khoảng trắng thành 1
    return t


def tokenize_vi(s: str) -> List[str]:
    """
    Tokenize văn bản tiếng Việt thành các từ

    Args:
        s (str): Văn bản cần tokenize

    Returns:
        list: Danh sách các từ đã được lowercase
    """
    return re.findall(r"\w+", (s or "").lower(), flags=re.UNICODE)


def _normalize_vi_for_match(text: str) -> str:
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn").lower()


def _merge_standalone_citation_lines(text: str) -> str:
    lines = []
    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if re.fullmatch(r"(?:\[\d+\]\s*)+", line):
            if lines:
                lines[-1] = f"{lines[-1].rstrip()} {line}"
            else:
                lines.append(line)
        else:
            lines.append(line)
    return "\n".join(lines)


def _normalize_placeholder_citations(
    text: str,
    num_passages: int = 0,
    actions: Optional[List[str]] = None,
) -> str:
    """Remove Qwen-style placeholder citations such as [n], [n1], or n [1]."""
    if not text:
        return text

    changed = False
    max_num = max(1, num_passages or 1)

    def mark_changed() -> None:
        nonlocal changed
        changed = True

    def replace_n_number(match: re.Match) -> str:
        mark_changed()
        ref = int(match.group(1))
        if num_passages > 0:
            ref = max(1, min(ref, max_num))
        return f"[{ref}]"

    result = re.sub(r"\[(?:n|N)(\d+)\]", replace_n_number, text)

    placeholder_patterns = [
        (r"\[(?:n|N)\]\s*(\[\d+\])", r"\1"),
        (r"(\[\d+\])\s*\[(?:n|N)\]", r"\1"),
        (r"(?m)^\s*(?:n|N)\s*(\[\d+\])\s*$", r"\1"),
        (r"(?m)^(\s*[-*•]?\s*)(?:n|N)\s*(\[\d+\])", r"\1\2"),
        (r"\b(?:n|N)\s+(\[\d+\])", r"\1"),
    ]
    for pattern, replacement in placeholder_patterns:
        updated = re.sub(pattern, replacement, result)
        if updated != result:
            mark_changed()
            result = updated

    updated = re.sub(r"\[(?:n|N)\]", "", result)
    if updated != result:
        mark_changed()
        result = updated

    result = re.sub(r"[ \t]+([,.;:])", r"\1", result)
    result = re.sub(r"[ \t]{2,}", " ", result)
    result = re.sub(r"\n{3,}", "\n\n", result)

    if changed and actions is not None:
        actions.append("normalized_placeholder_citations")
    return result


def _drop_irrelevant_object_lines(text: str, question: Optional[str]) -> str:
    q = _normalize_vi_for_match(question or "")
    if "giang vien" not in q or "nhiem vu" not in q or "hoc vien" in q:
        return text

    kept = []
    in_hoc_vien_section = False
    for line in text.split("\n"):
        raw_probe = line.strip()
        probe = raw_probe.lower().lstrip("-•*0123456789. ")
        probe = probe.replace("**", "")
        normalized_probe = _normalize_vi_for_match(probe)

        if re.match(r"^\s*\d+[.)]\s+\S+", raw_probe):
            in_hoc_vien_section = normalized_probe.startswith("hoc vien")

        hoc_vien_only = normalized_probe.startswith(
            ("hoc vien", "nhung hoc vien")
        )
        if not (in_hoc_vien_section or hoc_vien_only):
            kept.append(line)
    return "\n".join(kept)


def _compact_list_heavy_answer(text: str) -> str:
    lines = text.split("\n")
    out = []
    buffer = []

    def flush_buffer():
        if len(buffer) >= 9:
            short_count = sum(1 for item in buffer if len(item.split()) <= 7)
            fragment_count = sum(
                1 for item in buffer
                if not re.search(r"[\[\].:;!?]", item)
            )
            if (
                short_count >= len(buffer) * 0.8
                and fragment_count >= len(buffer) * 0.8
            ):
                for idx in range(0, len(buffer), 3):
                    out.append("- " + "; ".join(buffer[idx: idx + 3]))
                buffer.clear()
                return
        out.extend(f"- {item}" for item in buffer)
        buffer.clear()

    for line in lines:
        match = re.match(r"^\s*[-*•]\s+(.+)$", line)
        if match:
            buffer.append(match.group(1).strip())
            continue
        flush_buffer()
        out.append(line)

    flush_buffer()
    return "\n".join(out)


def _append_citation_to_last_line(text: str, citation: str) -> str:
    lines = text.split("\n")
    for idx in range(len(lines) - 1, -1, -1):
        if lines[idx].strip():
            if not re.search(r"\[\d+\]", lines[idx]):
                lines[idx] = f"{lines[idx].rstrip()} {citation}"
            break
    return "\n".join(lines)


def _drop_question_echo_heading(text: str, question: Optional[str], actions: List[str]) -> str:
    if not question:
        return text

    lines = text.split("\n")
    if not lines:
        return text

    first = lines[0].strip()
    q_norm = _normalize_vi_for_match(question).rstrip("?").strip()
    first_norm = _normalize_vi_for_match(
        re.sub(r"^[#*\s]+|[#*\s]+$", "", first)
    ).rstrip("?").strip()

    if q_norm and first_norm == q_norm:
        actions.append("removed_question_echo_heading")
        return "\n".join(lines[1:]).lstrip()
    return text


def _fix_repeated_condition_phrase(text: str, actions: List[str]) -> str:
    fixed = re.sub(
        r"(?i)điều kiện được miễn điều kiện về",
        "điều kiện được miễn về",
        text,
    )
    if fixed != text:
        actions.append("fixed_repeated_condition_phrase")
    return fixed


def _flatten_condition_heading_lists(text: str, actions: List[str]) -> str:
    """Normalize numbered bold headings while preserving child bullet structure."""
    lines = text.split("\n")
    out = []
    i = 0
    changed = False

    while i < len(lines):
        line = lines[i]
        heading = re.match(
            r"^\s*\d+[.)]\s+\*\*(.+?)\*\*\s*(\[\d+\])?\s*$",
            line,
        )
        if not heading:
            out.append(line)
            i += 1
            continue

        label = heading.group(1).strip().rstrip(":")
        citation = f" {heading.group(2)}" if heading.group(2) else ""
        if _institution_key(label):
            out.append(f"**{label}**{citation}")
        else:
            out.append(f"- **{label}:**{citation}")
        i += 1
        changed = True

    if changed:
        actions.append("flattened_condition_heading_lists")
    return "\n".join(out)


def _close_dangling_condition_intro_lines(text: str, actions: List[str]) -> str:
    """Turn orphan "các điều kiện sau:" lines into complete cited sentences."""
    lines = text.split("\n")
    changed = False
    dangling_pattern = re.compile(
        r"đáp ứng các điều kiện sau\s*[:.]?\s*(\[\d+\])?\s*[:.]?\s*$",
        flags=re.IGNORECASE,
    )

    def next_significant_line(start: int) -> str:
        for candidate in lines[start:]:
            if candidate.strip():
                return candidate.strip()
        return ""

    for idx, line in enumerate(lines):
        stripped = line.strip()
        match = dangling_pattern.search(stripped)
        if not match:
            continue

        next_line = next_significant_line(idx + 1)
        if next_line and not _institution_key(next_line):
            continue

        citation = f" {match.group(1)}" if match.group(1) else ""
        lines[idx] = dangling_pattern.sub(f"đáp ứng quy định{citation}.", line)
        changed = True

    if changed:
        actions.append("closed_dangling_condition_intro")
    return "\n".join(lines)


def _normalize_source_header_for_match(text: str) -> str:
    normalized = _normalize_vi_for_match(text)
    normalized = re.sub(r"\[\d+\]", " ", normalized)
    normalized = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", normalized)
    normalized = re.sub(r"[^\w\s]+", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def _drop_context_header_lines(
    text: str,
    context: Optional[str],
    actions: List[str],
) -> str:
    """Remove copied context source headers from generated answer body."""
    if not context:
        return text

    context_headers = {
        _normalize_source_header_for_match(match.group(1))
        for match in re.finditer(r"(?m)^\[\d+\]\s+(.+)$", context or "")
    }
    context_headers = {header for header in context_headers if header}
    if not context_headers:
        return text

    kept = []
    changed = False
    for line in text.split("\n"):
        normalized = _normalize_source_header_for_match(line)
        if normalized and normalized in context_headers:
            changed = True
            continue
        kept.append(line)

    if changed:
        actions.append("dropped_context_header_lines")
    return "\n".join(kept)


def _compact_rewrite_from_context(context: Optional[str], question: Optional[str]) -> str:
    if not context:
        return ""

    q_terms = {
        t for t in re.findall(r"\w+", _normalize_vi_for_match(question or ""))
        if len(t) > 3 and t not in {"dieu", "kien", "nhiem", "duoc", "nhung", "gi"}
    }
    parts = []
    passage_pattern = re.compile(r"^\[(\d+)\][^\n]*\n(.*?)(?=^\[\d+\]|\Z)", re.M | re.S)
    for num, body in passage_pattern.findall(context):
        candidates = []
        for raw_line in body.split("\n"):
            line = raw_line.strip()
            if not line or line.startswith(("===", "[...]", "(Nguồn")):
                continue
            score = sum(1 for term in q_terms if term in _normalize_vi_for_match(line))
            if score > 0 or not q_terms:
                candidates.append((score, line))
        candidates.sort(key=lambda item: item[0], reverse=True)
        for _, line in candidates[:2]:
            line = re.sub(r"^\s*[a-zđ]\)\s*", "", line, flags=re.IGNORECASE)
            line = re.sub(r"^\s*\d+\.\s*", "", line)
            if line and len(line) > 12:
                parts.append(f"{line.rstrip('.;')} [{num}]")
        if len(parts) >= 4:
            break

    return "; ".join(parts[:4]).strip()


def _tokens_for_overlap(text: str) -> set:
    return {
        token for token in re.findall(r"\w+", _normalize_vi_for_match(text))
        if len(token) > 3 and token not in {
            "dieu", "kien", "nhiem", "duoc", "nhung", "trong", "theo",
            "nguoi", "phai", "thuc", "hien", "cong", "tac",
        }
    }


def _context_passage_tokens(context: Optional[str]) -> List[tuple]:
    if not context:
        return []

    passages = []
    pattern = re.compile(r"^\[(\d+)\][^\n]*\n(.*?)(?=^\[\d+\]|\Z)", re.M | re.S)
    for num, body in pattern.findall(context):
        passages.append((int(num), _tokens_for_overlap(body)))
    return passages


def _best_citation_for_fragment(fragment: str, passages: List[tuple]) -> int:
    fragment_tokens = _tokens_for_overlap(fragment)
    if not passages or not fragment_tokens:
        return 1

    best_num = passages[0][0]
    best_score = -1
    for num, tokens in passages:
        score = len(fragment_tokens & tokens)
        if score > best_score:
            best_num = num
            best_score = score
    return best_num


def _institution_key(text: str) -> Optional[str]:
    normalized = _normalize_vi_for_match(text)
    if any(term in normalized for term in ("truong sq/dh", "truong si quan", "truong dai hoc")):
        return "truong_sq_dh"
    if any(term in normalized for term in ("hv chuyen nganh", "hoc vien chuyen nganh")):
        return "hoc_vien_chuyen_nganh"
    if any(term in normalized for term in ("truong cd", "truong cao dang")):
        return "truong_cao_dang"
    if any(term in normalized for term in ("truong tc", "truong trung cap")):
        return "truong_trung_cap"
    return None


def _context_institution_citations(context: Optional[str]) -> dict:
    if not context:
        return {}

    mapping = {}
    pattern = re.compile(r"^\[(\d+)\][^\n]*\n(.*?)(?=^\[\d+\]|\Z)", re.M | re.S)
    for num_text, body in pattern.findall(context):
        key = _institution_key(body)
        if key and key not in mapping:
            mapping[key] = int(num_text)
    return mapping


def _add_missing_citations_by_overlap(
    text: str,
    context: Optional[str],
    num_passages: int,
) -> str:
    """Preserve generated answer and append likely citations to factual lines."""
    passages = _context_passage_tokens(context)
    fallback_num = passages[0][0] if passages else 1
    max_num = num_passages or (max((num for num, _ in passages), default=1))
    fallback_num = max(1, min(fallback_num, max_num))

    lines = text.split("\n")
    changed = False
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or re.search(r"\[\d+\]", stripped):
            continue

        is_list_item = bool(re.match(r"^\s*(?:[-*•]|\d+[.)])\s+", stripped))
        is_heading = stripped.endswith(":") and len(stripped.split()) <= 12
        is_sentence = len(stripped.split()) >= 6

        if is_heading or not ((is_list_item and is_sentence) or is_sentence):
            continue

        citation_num = _best_citation_for_fragment(stripped, passages)
        citation_num = max(1, min(citation_num, max_num))
        lines[idx] = f"{line.rstrip()} [{citation_num}]"
        changed = True

    result = "\n".join(lines)
    if changed:
        return result
    return _append_citation_to_last_line(result, f"[{fallback_num}]")


def _ensure_line_level_citations(
    text: str,
    context: Optional[str],
    num_passages: int,
    actions: List[str],
) -> str:
    """Add citations to factual list/sentence lines that lack them."""
    if num_passages <= 0 or "không tìm thấy" in (text or "").lower():
        return text

    passages = _context_passage_tokens(context)
    max_num = num_passages
    if max_num <= 0:
        return text

    changed = False
    lines = []
    institution_citations = _context_institution_citations(context)
    current_group_ref: Optional[int] = None
    for line in text.split("\n"):
        stripped = line.strip()
        content = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", stripped).strip()
        group_key = _institution_key(content)
        if group_key:
            current_group_ref = institution_citations.get(group_key)
        is_list_item = content != stripped
        is_heading = (
            stripped.endswith(":")
            or bool(re.fullmatch(r"[-*•\d.)\s]*\*\*[^*]+:?(\*\*)?\s*", stripped))
        )
        is_sentence = len(content.split()) >= 6

        is_factual_line = (
            stripped
            and not is_heading
            and (is_list_item or is_sentence)
            and is_sentence
        )
        if is_factual_line:
            citation_num = current_group_ref or _best_citation_for_fragment(content, passages)
            citation_num = max(1, min(citation_num, max_num))
            if re.search(r"\[\d+\]", stripped):
                updated = re.sub(r"\[\d+\]", f"[{citation_num}]", line)
                if updated != line:
                    line = updated
                    changed = True
            else:
                line = f"{line.rstrip()} [{citation_num}]"
                changed = True
        lines.append(line)

    if changed:
        actions.append("added_line_level_citations")
    return "\n".join(lines)


def _rewrite_exam_eligibility_answer(
    text: str,
    question: Optional[str],
    context: Optional[str],
    num_passages: int,
    actions: List[str],
) -> str:
    """Ensure inverse Điều 9.3a answer contains all three eligibility failures."""
    q = _normalize_vi_for_match(question or "")
    ctx = _normalize_vi_for_match(context or "")
    if not (
        "khong du dieu kien" in q
        and "du thi ket thuc hoc phan" in q
        and "80%" in ctx
        and "kiem tra" in ctx
        and "diem trung binh danh gia qua trinh" in ctx
    ):
        return text

    current = _normalize_vi_for_match(text)
    if all(term in current for term in ("80%", "kiem tra", "diem trung binh danh gia qua trinh")):
        return text

    passages = _context_passage_tokens(context)
    citation_num = _best_citation_for_fragment(
        "tham gia học tập kiểm tra điểm trung bình đánh giá quá trình",
        passages,
    )
    citation_num = max(1, min(citation_num, max(1, num_passages or 1)))
    citation = f"[{citation_num}]"
    actions.append("rewrote_exam_eligibility_from_context")
    return "\n".join(
        [
            f"- Tham gia học tập trên lớp dưới 80% tổng thời gian quy định của học phần {citation}.",
            f"- Không dự đủ số lần kiểm tra thường xuyên, kiểm tra định kì theo quy định của học phần {citation}.",
            f"- Điểm trung bình đánh giá quá trình dưới 5,0 điểm {citation}.",
        ]
    )


def _rewrite_retake_answer(
    text: str,
    question: Optional[str],
    context: Optional[str],
    num_passages: int,
    actions: List[str],
) -> str:
    """Ensure Điều 9 retake answers include both retake score conditions."""
    q = _normalize_vi_for_match(question or "")
    ctx = _normalize_vi_for_match(context or "")
    if "thi lai" not in q:
        return text
    if any(term in q for term in ("khong phai", "khong can", "mien")):
        return text
    if not (
        "diem danh gia hoc phan duoi 5" in ctx
        and "diem thi ket thuc hoc phan duoi 5" in ctx
    ):
        return text

    current = _normalize_vi_for_match(text)
    if (
        "diem danh gia hoc phan duoi 5" in current
        and "diem thi ket thuc hoc phan duoi 5" in current
    ):
        return text

    passages = _context_passage_tokens(context)
    citation_num = _best_citation_for_fragment(
        "điểm đánh giá học phần dưới 5,0 điểm thi kết thúc học phần dưới 5,0",
        passages,
    )
    citation_num = max(1, min(citation_num, max(1, num_passages or 1)))
    citation = f"[{citation_num}]"
    actions.append("rewrote_retake_answer_from_context")
    return "\n".join(
        [
            f"- Khi đã dự thi kết thúc học phần nhưng điểm đánh giá học phần dưới 5,0 điểm {citation}.",
            f"- Khi điểm đánh giá học phần từ 5,0 điểm trở lên nhưng điểm thi kết thúc học phần dưới 5,0 điểm {citation}.",
        ]
    )


def _fix_starter_lecturer_time_alternative(
    text: str,
    question: Optional[str],
    context: Optional[str],
    actions: List[str],
) -> str:
    """Replace Qwen's vague starter-lecturer time alternative with source wording."""
    q = _normalize_vi_for_match(question or "")
    ctx = _normalize_vi_for_match(context or "")
    current = _normalize_vi_for_match(text)
    if not (
        "giang vien" in q
        and "khoi dau" in q
        and "hoac co bang thac si tro len" in ctx
        and "ban chat tuong duong" in current
    ):
        return text

    fixed = re.sub(
        r"hoặc\s+có\s+bản\s+chất\s+tương\s+đương",
        "hoặc có bằng thạc sĩ trở lên",
        text,
        flags=re.IGNORECASE,
    )
    if fixed != text:
        actions.append("fixed_starter_lecturer_time_alternative")
    return fixed


def _rewrite_starter_lecturer_answer(
    text: str,
    question: Optional[str],
    context: Optional[str],
    num_passages: int,
    actions: List[str],
) -> str:
    """Stabilize starter lecturer condition answers across institution groups."""
    q = _normalize_vi_for_match(question or "")
    ctx = _normalize_vi_for_match(context or "")
    if not ("giang vien" in q and "khoi dau" in q and "dieu kien" in q):
        return text
    if not (
        "giang vien truong si quan" in ctx
        and "giang vien hoc vien chuyen nganh" in ctx
        and "giang vien truong cao dang" in ctx
    ):
        return text

    current = _normalize_vi_for_match(text)
    missing_core = (
        current.count("cong nghe thong tin") < 3
        or "chung chi boi duong nghiep vu su pham" not in current
        or "bang thac si tro len" not in current
        or "ban chat" in current
    )
    if not missing_core:
        return text

    mapping = _context_institution_citations(context)
    sq_ref = max(1, min(mapping.get("truong_sq_dh", 1), max(1, num_passages or 1)))
    cd_ref = max(1, min(mapping.get("truong_cao_dang", 2), max(1, num_passages or 1)))
    hv_ref = max(1, min(mapping.get("hoc_vien_chuyen_nganh", 3), max(1, num_passages or 1)))
    actions.append("rewrote_starter_lecturer_from_context")
    return "\n\n".join(
        [
            "\n".join(
                [
                    "**TRƯỜNG SQ/ĐH**",
                    f"- Bằng cấp: Có bằng tốt nghiệp đại học trở lên phù hợp với chuyên ngành giảng dạy; đã qua chương trình đào tạo, bồi dưỡng kiến thức quân sự, chính trị theo quy định của Bộ Quốc phòng; có chứng chỉ bồi dưỡng nghiệp vụ sư phạm cho giảng viên, trừ trường hợp được nguồn loại trừ [{sq_ref}].",
                    f"- Thời gian công tác: Có thời gian làm công tác giảng dạy tối thiểu 01 năm tính đến thời điểm đăng ký hồ sơ xét duyệt chức danh Giảng viên, đang làm công tác giảng dạy đào tạo ở bậc đại học tại trường đại học, trường sĩ quan hoặc có bằng thạc sĩ trở lên [{sq_ref}].",
                    f"- Trình độ ngoại ngữ: Có trình độ bậc 2 trở lên đối với một ngoại ngữ thông dụng; giảng viên giảng dạy ngoại ngữ thì ngoại ngữ thứ hai phải đạt bậc 2 [{sq_ref}].",
                    f"- Trình độ công nghệ thông tin: Có trình độ công nghệ thông tin đạt chuẩn kỹ năng sử dụng công nghệ thông tin cơ bản [{sq_ref}].",
                ]
            ),
            "\n".join(
                [
                    "**HV CHUYÊN NGÀNH**",
                    f"- Bằng cấp: Có bằng tốt nghiệp đại học trở lên phù hợp với chuyên ngành giảng dạy; đã qua chương trình đào tạo, bồi dưỡng kiến thức quân sự, chính trị theo quy định của Bộ Quốc phòng; có chứng chỉ bồi dưỡng nghiệp vụ sư phạm cho giảng viên, trừ trường hợp được nguồn loại trừ [{hv_ref}].",
                    f"- Thời gian công tác: Có thời gian làm công tác giảng dạy tối thiểu 01 năm tính đến thời điểm đăng ký hồ sơ xét duyệt chức danh Giảng viên, đang làm công tác giảng dạy đào tạo đại học, sau đại học tại học viện hoặc có bằng thạc sĩ trở lên [{hv_ref}].",
                    f"- Trình độ ngoại ngữ: Có trình độ bậc 2 trở lên đối với một ngoại ngữ thông dụng; giảng viên giảng dạy ngoại ngữ thì ngoại ngữ thứ hai phải đạt bậc 2 [{hv_ref}].",
                    f"- Trình độ công nghệ thông tin: Có trình độ công nghệ thông tin đạt chuẩn kỹ năng sử dụng công nghệ thông tin cơ bản [{hv_ref}].",
                ]
            ),
            "\n".join(
                [
                    "**TRƯỜNG CĐ**",
                    f"- Bằng cấp: Có bằng tốt nghiệp cao đẳng trở lên phù hợp với chuyên ngành giảng dạy; đã qua chương trình đào tạo, bồi dưỡng kiến thức quân sự, chính trị theo quy định của Bộ Quốc phòng; có chứng chỉ bồi dưỡng nghiệp vụ sư phạm cho giảng viên, trừ trường hợp được nguồn loại trừ [{cd_ref}].",
                    f"- Thời gian công tác: Có thời gian làm công tác giảng dạy tối thiểu 01 năm tính đến thời điểm đăng ký hồ sơ xét duyệt chức danh Giảng viên, đang làm công tác giảng dạy đào tạo ở bậc cao đẳng của trường ứng viên đang công tác hoặc có bằng thạc sĩ trở lên [{cd_ref}].",
                    f"- Trình độ ngoại ngữ: Có trình độ bậc 1 trở lên đối với một ngoại ngữ thông dụng; giảng viên giảng dạy ngoại ngữ thì ngoại ngữ thứ hai phải đạt bậc 1 [{cd_ref}].",
                    f"- Trình độ công nghệ thông tin: Có trình độ công nghệ thông tin đạt chuẩn kỹ năng sử dụng công nghệ thông tin cơ bản [{cd_ref}].",
                ]
            ),
        ]
    )


def _normalize_bracket_enumerations(
    text: str,
    context: Optional[str],
    num_passages: int,
    actions: List[str],
) -> str:
    """Fix lines that use [1], [2] as numbering instead of citation refs."""
    lines = text.split("\n")
    leading = []
    pattern = re.compile(r"^\s*\[(\d+)\]\s+(.+)$")

    for idx, line in enumerate(lines):
        match = pattern.match(line)
        if match:
            leading.append((idx, int(match.group(1)), match.group(2).strip()))

    if not leading:
        return text

    max_num = max(1, num_passages)
    sequence_like = len(leading) >= 2 or any(num > max_num for _, num, _ in leading)
    passages = _context_passage_tokens(context)

    for idx, num, body in leading:
        if sequence_like:
            citation_num = _best_citation_for_fragment(body, passages)
            citation_num = max(1, min(citation_num, max_num))
            lines[idx] = f"- {body} [{citation_num}]"
        elif 1 <= num <= max_num:
            lines[idx] = f"{body} [{num}]"
        else:
            citation_num = _best_citation_for_fragment(body, passages)
            citation_num = max(1, min(citation_num, max_num))
            lines[idx] = f"{body} [{citation_num}]"

    actions.append(
        "converted_bracket_enumerations"
        if sequence_like
        else "moved_leading_citation_to_end"
    )
    return "\n".join(lines)


def _clamp_out_of_range_citations(
    text: str,
    context: Optional[str],
    num_passages: int,
    actions: List[str],
) -> str:
    if num_passages <= 0:
        return text

    passages = _context_passage_tokens(context)
    changed = False
    lines = []

    for line in text.split("\n"):
        def replace_ref(match):
            nonlocal changed
            ref = int(match.group(1))
            if 1 <= ref <= num_passages:
                return match.group(0)
            changed = True
            citation_num = _best_citation_for_fragment(line, passages)
            citation_num = max(1, min(citation_num, num_passages))
            return f"[{citation_num}]"

        lines.append(re.sub(r"\[(\d+)\]", replace_ref, line))

    if changed:
        actions.append("clamped_out_of_range_citations")
    return "\n".join(lines)


def _correct_truong_khoa_scope(
    text: str,
    question: Optional[str],
    context: Optional[str],
    actions: Optional[List[str]] = None,
) -> str:
    q = _normalize_vi_for_match(question or "")
    ctx = _normalize_vi_for_match(context or "")
    if "truong khoa" not in q:
        return text
    if "cac khoa giang vien" not in ctx:
        return text

    def remove_personal_overstatement(value: str) -> str:
        updated_lines = []
        changed_local = False
        for line in value.split("\n"):
            match = re.match(r"^(\s*[-*•]\s+)(.+)$", line)
            if not match:
                updated_lines.append(line)
                continue
            content = match.group(2)
            cleaned = re.sub(
                r"^trưởng khoa\s+(?:có\s+nhiệm\s+vụ\s+)?",
                "",
                content,
                flags=re.IGNORECASE,
            )
            if cleaned != content:
                cleaned = cleaned[:1].upper() + cleaned[1:] if cleaned else cleaned
                line = f"{match.group(1)}{cleaned}"
                changed_local = True
            updated_lines.append(line)
        if changed_local and actions is not None:
            actions.append("removed_truong_khoa_personal_overstatement")
        return "\n".join(updated_lines)

    if _normalize_vi_for_match(text).startswith("theo muc cac khoa giang vien"):
        return remove_personal_overstatement(text)

    scoped = re.sub(
        r"(?i)^\s*trưởng khoa\s+có\s+nhiệm\s+vụ(?:\s+như\s+sau)?",
        "Theo mục các khoa giảng viên, nhiệm vụ",
        text,
        count=1,
    )
    if scoped != text:
        if actions is not None:
            actions.append("corrected_truong_khoa_scope")
        return remove_personal_overstatement(scoped)
    if actions is not None:
        actions.append("corrected_truong_khoa_scope")
    return remove_personal_overstatement(f"Theo mục các khoa giảng viên:\n{text.lstrip()}")


def normalize_streaming_answer_text(
    text: str,
    question: Optional[str] = None,
    context: Optional[str] = None,
    num_passages: int = 0,
) -> tuple[str, List[str]]:
    """Normalize streaming final answer while preserving valid generated structure."""
    actions: List[str] = []
    if not text:
        return text, actions

    result = _normalize_placeholder_citations(text, num_passages, actions)
    result = _merge_standalone_citation_lines(result)
    result = _drop_question_echo_heading(result, question, actions)
    result = _fix_repeated_condition_phrase(result, actions)
    result = _drop_irrelevant_object_lines(result, question)
    result = _flatten_condition_heading_lists(result, actions)
    result = _close_dangling_condition_intro_lines(result, actions)
    result = _compact_list_heavy_answer(result)
    result = _normalize_bracket_enumerations(result, context, num_passages, actions)
    result = _clamp_out_of_range_citations(result, context, num_passages, actions)
    result = _correct_truong_khoa_scope(result, question, context, actions)
    result = _rewrite_exam_eligibility_answer(
        result, question, context, num_passages, actions
    )
    result = _rewrite_retake_answer(
        result, question, context, num_passages, actions
    )
    result = _fix_starter_lecturer_time_alternative(
        result, question, context, actions
    )
    result = _rewrite_starter_lecturer_answer(
        result, question, context, num_passages, actions
    )
    result = _drop_context_header_lines(result, context, actions)
    result = _ensure_line_level_citations(result, context, num_passages, actions)
    result = _merge_standalone_citation_lines(result)

    if not result.strip():
        fallback = _compact_rewrite_from_context(context, question)
        if fallback:
            actions.append("fallback_rewrite_from_context")
        return fallback.strip(), actions

    is_not_found = "không tìm thấy" in result.lower()
    if not is_not_found and not re.search(r"\[\d+\]", result):
        result = _add_missing_citations_by_overlap(result, context, num_passages)
        actions.append("added_missing_citations")

    return result.strip(), actions


def lightweight_validate_answer_text(
    text: str,
    question: Optional[str] = None,
    context: Optional[str] = None,
    num_passages: int = 0,
) -> str:
    """Cheap post-generation validation/normalization for streaming answers."""
    result, _actions = normalize_streaming_answer_text(
        text,
        question=question,
        context=context,
        num_passages=num_passages,
    )
    return result


def clean_response_text(text: str, question: Optional[str] = None, ctx_articles: Optional[List[str]] = None) -> str:
    """
    Làm sạch và chuẩn hóa text response để tránh các lỗi thuật ngữ
    và đảm bảo tuân thủ prompt requirements

    Args:
        text: Raw response from LLM
        question: Original question for echo detection/stripping
        ctx_articles: List of article titles from passages for hallucination check

    Returns:
        Cleaned and normalized text
    """
    if not text:
        return text

    # === Strip thinking block (Qwen3, DeepSeek, etc.) ===
    # Xu ly ca block co noi dung va block rong — DAT TRUOC moi regex khac
    # vi thinking content co the match meta_patterns → gay false positive
    text = re.sub(r'<think>.*?</think>\s*', '', text, flags=re.DOTALL)
    # Xu ly truong hop <think> mo nhung khong dong (bi cat boi max_tokens)
    text = re.sub(r'<think>.*$', '', text, flags=re.DOTALL)

    # === Strip echo prefix (model repeats question at answer start) ===
    if question:
        q_norm = question.strip().rstrip('?').strip()
        if q_norm and text.strip().lower().startswith(q_norm.lower()):
            text = text.strip()[len(q_norm):].lstrip('?\n :').strip()

    # === Strip English filler words in Vietnamese answers ===
    text = re.sub(
        r'\b(Specifically|However|Moreover|Furthermore|Additionally|In particular)\b[,.]?\s*',
        '', text
    )

    # === Strip hallucinated article references (Điều N not in passages) ===
    if ctx_articles:
        valid_nums = set()
        for art in ctx_articles:
            for m in re.findall(r'Điều\s+(\d+)', str(art)):
                valid_nums.add(int(m))
        if valid_nums:
            def _replace_hallucinated(m):
                num = int(m.group(1))
                if num not in valid_nums:
                    return ''  # strip hallucinated reference
                return m.group(0)
            text = re.sub(r'(?:theo |tại )?Điều\s+(\d+)\.?\s*', _replace_hallucinated, text)

    # ===== PROMPT COMPLIANCE ENFORCEMENT =====

    # 1. Remove meta-text patterns (LLM thường thêm những câu này)
    meta_patterns = [
        # Opening meta-text - catch all "Dựa trên..." variants
        r"^(Để trả lời|Tôi sẽ|Tôi có thể|Dưới đây là|Câu trả lời là|Theo tài liệu|Dựa vào|Căn cứ vào).*?\n",
        r"^Dựa trên.*?\n",  # Catch all: "Dựa trên ngữ cảnh...", "Dựa trên tham khảo...", etc.
        r"^Theo.*?được cung cấp.*?\n",
        r"^Để trả lời.*?như sau:?\s*\n",
        r"^Theo thông tin.*?\n",
        # Closing meta-text / trailing filler
        r"(Hy vọng.*?giúp ích|Nếu bạn cần.*?thêm|Vui lòng.*?thêm|Chúc.*?may mắn).*?$",
        r"Nếu có thêm thông tin.*?bổ sung.*?$",
        r"Nếu cần thêm.*?liên hệ.*?$",
        r"Điều kiện cụ thể (sẽ|có thể).*?$",
        r"Tùy thuộc vào.*?$",
        # Trailing filler / unnecessary disclaimers
        r"Nếu thông tin còn thiếu.*?$",
        r"[Cc]ần kiểm chứng thêm.*?$",
        r"[Cc]ần liên hệ.*?cơ quan.*?$",
        # "Lưu ý" sections that are not from source documents
        r"\n+#{0,3}\s*Lưu ý:?\s*\n([-•*]\s*(Nếu|Cần|Các|Tùy|Điều kiện).*?\n?)+$",
    ]

    cleaned_text = text
    for pattern in meta_patterns:
        cleaned_text = re.sub(
            pattern, "", cleaned_text, flags=re.MULTILINE | re.IGNORECASE
        )

    # 2. Remove code blocks (không được sử dụng theo prompt)
    cleaned_text = re.sub(r"```.*?```", "", cleaned_text, flags=re.DOTALL)
    cleaned_text = re.sub(r"`[^`]+`", "", cleaned_text)  # inline code

    # 3. Word limit enforcement removed - max_tokens already controls output length
    # Previously truncated to 200 words which cut off detailed answers

    # 4. Remove excessive formatting
    cleaned_text = re.sub(r"\*{3,}", "**", cleaned_text)  # Max 2 stars

    # ===== THUẬT NGỮ CORRECTIONS =====
    corrections = {
        "Thời gạch đầu dòng": "Thời gian công tác",
        "thời gạch đầu dòng": "thời gian công tác",
        "Thời gian gạch đầu dòng": "Thời gian công tác",
        "thời gian gạch đầu dòng": "thời gian công tác",
        "Kinh nghiệm gạch đầu dòng": "Kinh nghiệm công tác",
        "kinh nghiệm gạch đầu dòng": "kinh nghiệm công tác",
        "Năm gạch đầu dòng": "Năm kinh nghiệm",
        "năm gạch đầu dòng": "năm kinh nghiệm",
        "Bằng gạch đầu dòng": "Bằng cấp",
        "bằng gạch đầu dòng": "bằng cấp",
        "Học vị gạch đầu dòng": "Học vị",
        "học vị gạch đầu dòng": "học vị",
        "Chức danh gạch đầu dòng": "Chức danh",
        "chức danh gạch đầu dòng": "chức danh",
        "Điều kiện gạch đầu dòng": "Điều kiện",
        "điều kiện gạch đầu dòng": "điều kiện",
        "Yêu cầu gạch đầu dòng": "Yêu cầu",
        "yêu cầu gạch đầu dòng": "yêu cầu",
        "Tiêu chuẩn gạch đầu dòng": "Tiêu chuẩn",
        "tiêu chuẩn gạch đầu dòng": "tiêu chuẩn",
    }

    for wrong, correct in corrections.items():
        cleaned_text = cleaned_text.replace(wrong, correct)

    # ===== TEXT NORMALIZATION =====
    # IMPORTANT: Only collapse horizontal whitespace, NOT newlines
    cleaned_text = re.sub(r"[^\S\n]+", " ", cleaned_text)
    cleaned_text = re.sub(r"\n\s*\n\s*\n+", "\n\n", cleaned_text)

    # Ensure bullet points are on separate lines
    cleaned_text = re.sub(r"([^\n])(\s*•)", r"\1\n•", cleaned_text)
    cleaned_text = _normalize_placeholder_citations(cleaned_text)
    cleaned_text = _merge_standalone_citation_lines(cleaned_text)
    cleaned_text = _drop_irrelevant_object_lines(cleaned_text, question)
    cleaned_text = _compact_list_heavy_answer(cleaned_text)

    # Remove leading/trailing whitespace on each line
    lines = [line.strip() for line in cleaned_text.split("\n")]
    cleaned_text = "\n".join(lines)

    return cleaned_text.strip()


def estimate_tokens(text: str) -> int:
    """
    Ước tính số tokens trong text (rough estimate)

    Args:
        text: Input text

    Returns:
        Estimated token count
    """
    if not text:
        return 0
    # Rough estimate: 1 token ≈ 3 characters for Vietnamese
    return len(text) // 3





def nice_title(source: str) -> str:
    """
    Extract nice title from source path

    Args:
        source: File path or source string

    Returns:
        Clean title string
    """
    if not source:
        return "Unknown"
    # Remove path and extension
    import os

    name = os.path.basename(source)
    name = os.path.splitext(name)[0]
    # Replace underscores with spaces
    name = name.replace("_", " ").replace("-", " ")
    return name.title()
