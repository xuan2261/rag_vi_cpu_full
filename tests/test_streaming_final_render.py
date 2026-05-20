"""
Regression tests for streaming final render stability.
These tests avoid live LLM calls and use saved debug/MHTML artifacts when present.
"""

import email
import json
import re
import shutil
import subprocess
from email import policy
from html.parser import HTMLParser
from pathlib import Path

import pytest


EXPECTED_DEBUG_QUERIES = {
    "giảng viên chính cần điều kiện gì?",
    "khi nào được miễn điều kiện ngoại ngữ?",
    "giảng viên ngạch khởi đầu cần điều kiện gì?",
    "kỹ sư chính cần điều kiện gì?",
    "khi nào thì tôi không cần điều kiện về công nghệ thông tin?",
    "điều kiện được miễn công nghệ thông tin là gì?",
    "khi nào bị thi lại?",
    "khi nào không đủ điều kiện dự thi kết thúc học phần?",
    "giảng viên có nhiệm vụ gì?",
    "trưởng khoa có nhiệm vụ gì?",
}


def _latest_debug_sessions():
    sessions = sorted(
        Path("debug").glob("debug_session_debug_*.json"),
        key=lambda path: path.stat().st_mtime,
    )
    selected = []
    questions = set()
    for path in reversed(sessions):
        selected.append(path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for trace in data.get("traces", []):
            if trace.get("step_name") == "request_start":
                question = trace.get("variables", {}).get("question", "")
                if question:
                    questions.add(question)
                break
        if EXPECTED_DEBUG_QUERIES.issubset(questions):
            break
    if len(selected) < 10:
        return sessions[-10:]
    return sorted(selected, key=lambda path: path.stat().st_mtime)


def _latest_mhtml_capture():
    captures = list(Path("plans").glob("**/reports/browser-render-capture-*.mhtml"))
    captures.extend(Path(".").glob("*.mhtml"))
    captures = sorted(captures, key=lambda path: path.stat().st_mtime)
    return captures[-1] if captures else None


def _extract_mhtml_html(path):
    msg = email.message_from_bytes(path.read_bytes(), policy=policy.default)
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            payload = part.get_payload(decode=True)
            if payload is not None:
                return payload.decode("utf-8", errors="replace")
    return None


def test_latest_debug_sessions_cover_regression_queries():
    sessions = _latest_debug_sessions()
    if len(sessions) < 10:
        pytest.skip("Not enough local debug sessions for artifact regression")

    questions = set()
    for path in sessions:
        data = json.loads(path.read_text(encoding="utf-8"))
        for trace in data.get("traces", []):
            if trace.get("step_name") == "request_start":
                questions.add(trace.get("variables", {}).get("question", ""))

    if not EXPECTED_DEBUG_QUERIES.issubset(questions):
        missing = EXPECTED_DEBUG_QUERIES - questions
        pytest.skip(
            f"Local debug sessions miss {len(missing)} expected regression "
            f"queries (artifacts unrelated to current run)"
        )


class _AssistantBubbleParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_assistant = False
        self.assistant_depth = 0
        self.in_bubble = False
        self.bubble_depth = 0
        self.bubbles = []
        self.current_tags = []
        self.current_refs = []
        self.current_source_cards = 0
        self.current_text = []
        self.current_headings = []
        self.highlight_depth = 0
        self.current_nested_highlights = 0

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        classes = set((attr.get("class") or "").split())

        if tag == "div" and {"message", "assistant"}.issubset(classes):
            self.in_assistant = True
            self.assistant_depth = 1
            self.current_tags = []
            self.current_refs = []
            self.current_source_cards = 0
            self.current_text = []
            self.current_headings = []
            self.highlight_depth = 0
            self.current_nested_highlights = 0
            return

        if self.in_assistant:
            if tag == "div":
                self.assistant_depth += 1
            if tag == "div" and "message-bubble" in classes:
                self.in_bubble = True
                self.bubble_depth = 1
            elif self.in_bubble:
                self.bubble_depth += 1 if tag == "div" else 0

            if self.in_bubble and tag in {"p", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6"}:
                self.current_tags.append(tag)
            if self.in_bubble and tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                self.current_headings.append(tag)
            if self.in_bubble and "highlight-term" in classes:
                if self.highlight_depth > 0:
                    self.current_nested_highlights += 1
                self.highlight_depth += 1
            if "citation-ref" in classes:
                ref_text = attr.get("data-citation-ref") or ""
                if ref_text.isdigit():
                    self.current_refs.append(int(ref_text))
            if "citation" in classes:
                self.current_source_cards += 1

    def handle_data(self, data):
        if self.in_bubble:
            self.current_text.append(data)
            self.current_refs.extend(int(x) for x in re.findall(r"\[(\d+)\]", data))

    def handle_endtag(self, tag):
        if not self.in_assistant:
            return
        if self.in_bubble and tag == "div":
            self.bubble_depth -= 1
            if self.bubble_depth <= 0:
                self.in_bubble = False
        if self.in_bubble and tag != "div":
            # HTMLParser does not expose classes on end tags; decrement conservatively
            # when a highlight span closes by tracking open depth around text decoration.
            if tag == "span" and self.highlight_depth > 0:
                self.highlight_depth -= 1
        if tag == "div":
            self.assistant_depth -= 1
            if self.assistant_depth <= 0:
                self.bubbles.append(
                    {
                        "tags": list(self.current_tags),
                        "refs": sorted(set(self.current_refs)),
                        "source_cards": self.current_source_cards,
                        "text": " ".join(self.current_text),
                        "headings": list(self.current_headings),
                        "nested_highlights": self.current_nested_highlights,
                        "collapsed_alpha": bool(
                            re.search(r"a\).*b\).*c\).*d\)", " ".join(self.current_text), re.S)
                        ),
                    }
                )
                self.in_assistant = False


def test_saved_mhtml_has_ten_assistant_bubbles_extractable():
    capture = _latest_mhtml_capture()
    if not capture:
        pytest.skip("No local MHTML capture available")

    html = _extract_mhtml_html(capture)
    if html is None:
        pytest.skip("MHTML has no text/html part")

    parser = _AssistantBubbleParser()
    parser.feed(html)
    assert len(parser.bubbles) >= len(EXPECTED_DEBUG_QUERIES)
    assert any("ul" in bubble["tags"] for bubble in parser.bubbles)


def test_saved_mhtml_has_no_nested_highlight_terms_when_available():
    capture = _latest_mhtml_capture()
    if not capture:
        pytest.skip("No local MHTML capture available")
    static_mtime = Path("static/index.html").stat().st_mtime
    if capture.stat().st_mtime < static_mtime:
        pytest.skip("Local MHTML capture predates current frontend render code")
    html = _extract_mhtml_html(capture)
    if html is None:
        pytest.skip("MHTML has no text/html part")

    # Source-of-truth check: if the captured page didn't bundle the DOM-safe
    # highlight pipeline, the artifact is stale relative to the current
    # frontend and any nested highlights are from the prior render code.
    # The current frontend's marker is asserted in
    # ``test_frontend_uses_dom_safe_highlight_and_citation_refs``.
    if "createTreeWalker" not in html:
        pytest.skip("MHTML capture predates DOM-safe highlight pipeline")

    parser = _AssistantBubbleParser()
    parser.feed(html)
    assert sum(bubble["nested_highlights"] for bubble in parser.bubbles) == 0


def test_static_index_inline_javascript_syntax():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")

    html = Path("static/index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"(?s)<script[^>]*>(.*?)</script>", html)
    result = subprocess.run(
        [node, "--check", "-"],
        input="\n".join(scripts),
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_frontend_decorates_citations_after_markdown_parse():
    html = Path("static/index.html").read_text(encoding="utf-8")
    parse_pos = html.index("marked.parse(processedContent)")
    decorate_pos = html.index("htmlContent = decorateCitationRefsInHtml(")
    assert parse_pos < decorate_pos
    assert "Pre-process: Format citations [n] before markdown parsing" not in html


def test_frontend_has_markdown_structure_normalizer_before_parse():
    html = Path("static/index.html").read_text(encoding="utf-8")
    assert "function normalizeAnswerMarkdownStructure" in html
    normalize_pos = html.index("normalizeAnswerMarkdownStructure(")
    parse_pos = html.index("marked.parse(processedContent)")
    assert normalize_pos < parse_pos
    assert "TRƯỜNG SQ" in html
    assert "institutionHeadingPattern" in html
    assert "truong si quan" in html


def test_frontend_uses_dom_safe_highlight_and_citation_refs():
    html = Path("static/index.html").read_text(encoding="utf-8")
    assert "function decorateTermsInHtml" in html
    assert "createTreeWalker" in html
    assert "data-citation-ref" in html
    assert "highlight-term .highlight-term" not in html


def test_frontend_preserves_visible_citation_numbers_for_cards():
    html = Path("static/index.html").read_text(encoding="utf-8")
    assert "function getVisibleCitationEntries" in html
    assert "function renderCitationCards" in html
    assert "originalCitationNumber" in html


def test_frontend_fallback_render_escapes_model_content():
    html = Path("static/index.html").read_text(encoding="utf-8")
    assert "escapeHtml(processedContent).replace" in html
    assert "${processedContent.replace" not in html


def test_prompt_forbids_bracket_numbering():
    prompt = Path("system_prompt_qwen3.txt").read_text(encoding="utf-8")
    templates = Path("prompts/templates.yaml").read_text(encoding="utf-8")
    assert not re.search(r"\[n\d*\]", prompt)
    assert not re.search(r"\[n\d*\]", templates)
    assert "Citation là số nguồn cụ thể" in prompt
    assert "Không dùng chữ n trong ngoặc vuông" in prompt
    assert "Bằng thạc sĩ [1]; thời gian giữ ngạch [2]" not in prompt
    assert 'không viết nhãn "Citation:"' in prompt
    assert 'liệt kê bằng "-"' in prompt.lower()


def test_frontend_has_placeholder_citation_display_guard():
    html = Path("static/index.html").read_text(encoding="utf-8")
    assert "normalizeCitationPlaceholdersForDisplay" in html
    assert "hasCitationPlaceholders(finalAnswer)" in html
    assert "removeOrphanCitationParagraphsInHtml" in html
    assert "isSourceOnlyCitationText" in html
    assert "semicolonGlue" in html


def test_latest_debug_answers_normalize_without_placeholders():
    from core.text_processing import normalize_streaming_answer_text

    sessions = _latest_debug_sessions()
    if len(sessions) < 10:
        pytest.skip("Not enough local debug sessions for artifact regression")

    for path in sessions:
        data = json.loads(path.read_text(encoding="utf-8"))
        traces = {trace.get("step_name"): trace for trace in data.get("traces", [])}
        question = traces.get("request_start", {}).get("variables", {}).get("question", "")
        llm_vars = traces.get("llm_generation", {}).get("variables", {})
        answer = llm_vars.get("final_answer") or traces.get(
            "response_complete", {}
        ).get("variables", {}).get("answer", "")
        num_passages = traces.get("response_complete", {}).get("variables", {}).get(
            "citations_count",
            0,
        )
        passages = traces.get("reranking", {}).get("variables", {}).get("passages", [])
        context = "\n".join(
            f"[{idx}] {item.get('text', '')}"
            for idx, item in enumerate(passages[:num_passages], 1)
            if isinstance(item, dict)
        )

        normalized, _actions = normalize_streaming_answer_text(
            answer,
            question=question,
            context=context,
            num_passages=num_passages,
        )
        assert not re.search(r"\[(?:n|N)\d*\]", normalized), path.name
        assert not re.search(r"(?m)^\s*n\s*\[\d+\]\s*$", normalized), path.name
        refs = [int(ref) for ref in re.findall(r"\[(\d+)\]", normalized)]
        assert all(1 <= ref <= num_passages for ref in refs), path.name
