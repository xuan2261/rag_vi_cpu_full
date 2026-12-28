"""Shared document loader (txt/md/docx/pdf) for indexing and benchmarks.

Single source of truth so the index and the benchmark always see the same text.
DOCX equations are kept: Word stores them as OMML (``m:oMath``), which
``Paragraph.text`` silently drops. Old Equation Editor objects are images and
cannot be read, so a visible marker is written instead of losing them quietly.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable, Dict, List

logger = logging.getLogger(__name__)

__all__ = ["load_documents", "read_document", "read_docx", "omml_to_text"]

_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_IMAGE_FORMULA = "[Công thức dạng ảnh, xem văn bản gốc]"
_SUPPORTED = {"txt", "md", "docx", "pdf"}


def _kids(node, tag: str) -> str:
    child = node.find(f"{_M}{tag}")
    return omml_to_text(child) if child is not None else ""


def _group(expr: str) -> str:
    return expr if len(expr) <= 1 or expr.isalnum() else f"({expr})"


def omml_to_text(node) -> str:
    """Linearise an OMML node: fractions, sums, sub/superscripts, roots."""
    tag = node.tag
    if tag == f"{_M}t":
        return node.text or ""
    if tag == f"{_M}f":
        return f"{_group(_kids(node, 'num'))} / {_group(_kids(node, 'den'))}"
    if tag == f"{_M}sSub":
        return f"{_kids(node, 'e')}_{_kids(node, 'sub')}"
    if tag == f"{_M}sSup":
        return f"{_kids(node, 'e')}^{_group(_kids(node, 'sup'))}"
    if tag == f"{_M}sSubSup":
        return f"{_kids(node, 'e')}_{_kids(node, 'sub')}^{_group(_kids(node, 'sup'))}"
    if tag == f"{_M}rad":
        return f"√({_kids(node, 'e')})"
    if tag == f"{_M}nary":
        chr_el = node.find(f"{_M}naryPr/{_M}chr")
        symbol = chr_el.get(f"{_M}val") if chr_el is not None else "∫"
        low, high = _kids(node, "sub"), _kids(node, "sup")
        bounds = f"[{low}..{high}]" if low or high else ""
        return f"{symbol}{bounds} {_kids(node, 'e')}".rstrip()
    if tag == f"{_M}d":
        return "(" + ", ".join(omml_to_text(e) for e in node.findall(f"{_M}e")) + ")"
    parts = [omml_to_text(child) for child in node if not str(child.tag).endswith("Pr")]
    # Adjacent factors such as b_i n_i need a separator to stay readable.
    joined = ""
    for part in parts:
        if joined and part and "_" in part and joined[-1].isalnum():
            joined += " × "
        joined += part
    return joined


def _paragraph_text(p_el) -> str:
    out: List[str] = []

    def walk(node) -> None:
        for child in node:
            tag = child.tag
            if tag == f"{_M}oMath":
                out.append(f" {omml_to_text(child)} ")
            elif tag == f"{_W}t":
                out.append(child.text or "")
            elif tag == f"{_W}tab":
                if node.tag == f"{_W}r":
                    out.append("\t")
            elif tag in (f"{_W}br", f"{_W}cr"):
                out.append("\n")
            elif tag == f"{_W}object":
                out.append(f" {_IMAGE_FORMULA} ")
            elif tag not in (f"{_W}del", f"{_W}pPr", f"{_W}rPr"):
                walk(child)

    walk(p_el)
    return "".join(out)


def read_docx(path: str | Path, warn: Callable[[str], None] = logger.warning) -> str:
    """Extract paragraphs and tables in document order, including equations."""
    from docx import Document
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table

    doc = Document(str(path))
    parts: List[str] = []
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            text = _paragraph_text(child)
            if text.strip():
                parts.append(text)
        elif isinstance(child, CT_Tbl):
            for row in Table(child, doc).rows:
                seen, cells = set(), []
                for cell in row.cells:
                    if id(cell._tc) in seen:
                        continue
                    seen.add(id(cell._tc))
                    raw = " ".join(_paragraph_text(p._p) for p in cell.paragraphs)
                    cleaned = " ".join(raw.split())
                    if cleaned:
                        cells.append(cleaned)
                if cells:
                    parts.append(" | ".join(cells))
    text = "\n".join(parts)
    lost = text.count(_IMAGE_FORMULA)
    if lost:
        warn(f"{Path(path).name}: {lost} công thức dạng ảnh không đọc được, cần gõ lại trong Word")
    return text


def read_document(path: str | Path, warn: Callable[[str], None] = logger.warning) -> str:
    """Return the text of one supported file; raises on unreadable files."""
    p = Path(path)
    ext = p.suffix.lower().lstrip(".")
    if ext in ("txt", "md"):
        return p.read_text(encoding="utf-8", errors="ignore")
    if ext == "docx":
        return read_docx(p, warn)
    if ext == "pdf":
        import pypdf

        pages = [page.extract_text() or "" for page in pypdf.PdfReader(str(p)).pages]
        text = "\n".join(pages)
        if pages and len(text.strip()) < 20 * len(pages):
            warn(f"{p.name}: PDF scan, gần như không có chữ. Cần OCR trước khi index.")
        return text
    raise ValueError(f"Unsupported document type: {p.suffix}")


def load_documents(
    base: Path, warn: Callable[[str], None] = logger.warning
) -> List[Dict[str, str]]:
    """Load every supported document below ``base`` in a stable order."""
    docs: List[Dict[str, str]] = []
    if not base.exists():
        return docs
    for path in sorted(p for p in base.rglob("*") if p.is_file()):
        if path.suffix.lower().lstrip(".") not in _SUPPORTED or path.name.startswith("~$"):
            continue
        try:
            text = read_document(path, warn)
        except Exception as exc:
            warn(f"Failed to read {path.name}: {exc}")
            continue
        docs.append({"path": str(path), "text": text})
    return docs
