from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF


@dataclass
class PageContent:
    page_number: int
    text: str
    tables: list[str]   # markdown-formatted tables
    headers: list[str]  # section headers detected on this page


@dataclass
class ParsedDocument:
    file_path: str
    total_pages: int
    pages: list[PageContent]
    metadata: dict[str, str]


# ── Internal helpers ───────────────────────────────────────────────────────────

def _spans(page: fitz.Page) -> list[dict]:
    result = []
    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                result.append({
                    "text": span["text"],
                    "size": span["size"],
                    "bold": "bold" in span["font"].lower(),
                })
    return result


def _body_font_size(spans: list[dict]) -> float:
    sizes = [round(s["size"]) for s in spans if s["text"].strip()]
    if not sizes:
        return 10.0
    return float(Counter(sizes).most_common(1)[0][0])


def _extract_headers(spans: list[dict], body_size: float) -> list[str]:
    headers: list[str] = []
    seen: set[str] = set()
    for span in spans:
        text = span["text"].strip()
        if not text or len(text) < 3:
            continue
        is_header = span["size"] > body_size * 1.15 or span["bold"]
        if is_header and text not in seen:
            headers.append(text)
            seen.add(text)
    return headers


def _extract_tables(page: fitz.Page) -> list[str]:
    try:
        tables = page.find_tables().tables
    except Exception:
        return []

    result = []
    for table in tables:
        rows = table.extract()
        if not rows:
            continue
        header_row = rows[0]
        md = [
            "| " + " | ".join(str(c or "") for c in header_row) + " |",
            "| " + " | ".join("---" for _ in header_row) + " |",
        ]
        for row in rows[1:]:
            md.append("| " + " | ".join(str(c or "") for c in row) + " |")
        result.append("\n".join(md))
    return result


# ── Public API ─────────────────────────────────────────────────────────────────

def parse_pdf(file_path: str | Path) -> ParsedDocument:
    """Parse a PDF into structured per-page content with tables and headers."""
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"PDF not found: {file_path}")

    try:
        doc = fitz.open(str(file_path))
    except fitz.FileDataError as exc:
        raise ValueError(f"Corrupt or unreadable PDF: {file_path}") from exc

    pages: list[PageContent] = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text("text")
        span_list = _spans(page)
        body_size = _body_font_size(span_list)
        pages.append(PageContent(
            page_number=page_num + 1,
            text=text,
            tables=_extract_tables(page),
            headers=_extract_headers(span_list, body_size),
        ))

    metadata = {k: v for k, v in (doc.metadata or {}).items() if v}
    total = len(doc)
    doc.close()

    return ParsedDocument(
        file_path=str(file_path),
        total_pages=total,
        pages=pages,
        metadata=metadata,
    )
