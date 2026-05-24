from dataclasses import dataclass
from pathlib import Path

import tiktoken

from app.ingestion.parser import ParsedDocument

_ENC = tiktoken.get_encoding("cl100k_base")


@dataclass
class DocumentChunk:
    text: str
    source_file: str
    page_number: int
    section_title: str
    chunk_index: int
    document_type: str  # "financial_statement" | "insurance_policy"
    token_count: int


# ── Internal helpers ───────────────────────────────────────────────────────────

def _count_tokens(text: str) -> int:
    return len(_ENC.encode(text))


def _split_on_tokens(text: str, chunk_size: int, overlap: int) -> list[str]:
    tokens = _ENC.encode(text)
    if not tokens:
        return []
    chunks = []
    start = 0
    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))
        chunks.append(_ENC.decode(tokens[start:end]))
        if end == len(tokens):
            break
        start += chunk_size - overlap
    return chunks


# ── Public API ─────────────────────────────────────────────────────────────────

def chunk_document(
    doc: ParsedDocument,
    chunk_size: int = 512,
    overlap: int = 50,
    document_type: str = "financial_statement",
) -> list[DocumentChunk]:
    """Split a ParsedDocument into token-bounded chunks with section context."""
    chunks: list[DocumentChunk] = []
    chunk_index = 0
    current_section = "Introduction"

    for page in doc.pages:
        if page.headers:
            current_section = page.headers[0]

        # Embed the section header at the top of every page's content so each
        # chunk carries its section context even after splitting.
        content_parts = [f"{current_section}\n\n{page.text}"]
        for table_md in page.tables:
            content_parts.append(table_md)
        content = "\n\n".join(content_parts)

        for raw_chunk in _split_on_tokens(content, chunk_size, overlap):
            if not raw_chunk.strip():
                continue
            chunks.append(DocumentChunk(
                text=raw_chunk,
                source_file=Path(doc.file_path).name,
                page_number=page.page_number,
                section_title=current_section,
                chunk_index=chunk_index,
                document_type=document_type,
                token_count=_count_tokens(raw_chunk),
            ))
            chunk_index += 1

    return chunks
