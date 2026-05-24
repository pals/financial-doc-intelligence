import asyncio
import tempfile
from pathlib import Path

from app.core.logging import get_logger
from app.ingestion.chunker import DocumentChunk, chunk_document
from app.ingestion.parser import parse_pdf
from app.rag.vector_store import FAISSVectorStore
from app.utils.dynamo import update_job, write_doc_metadata

logger = get_logger(__name__)

# Per-document in-memory store: doc_id -> (FAISSVectorStore, all chunks)
# doc_id == job_id by convention.
_stores: dict[str, tuple[FAISSVectorStore, list[DocumentChunk]]] = {}


def get_doc_store(doc_id: str) -> FAISSVectorStore | None:
    entry = _stores.get(doc_id)
    return entry[0] if entry else None


def get_doc_chunks(doc_id: str) -> list[DocumentChunk] | None:
    entry = _stores.get(doc_id)
    return entry[1] if entry else None


def total_indexed_chunks() -> int:
    return sum(len(chunks) for _, chunks in _stores.values())


def _build_store(chunks: list[DocumentChunk]) -> FAISSVectorStore:
    store = FAISSVectorStore()
    store.add_documents(chunks)
    return store


async def ingest_document(
    job_id: str,
    file_bytes: bytes,
    filename: str,
    document_type: str = "financial_statement",
) -> None:
    """Full ingestion pipeline run as a FastAPI background task."""
    try:
        update_job(job_id, status="processing")

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = Path(tmp.name)

        try:
            parsed = await asyncio.to_thread(parse_pdf, tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)

        chunks = await asyncio.to_thread(chunk_document, parsed, 512, 50, document_type)
        store = await asyncio.to_thread(_build_store, chunks)

        doc_id = job_id
        _stores[doc_id] = (store, chunks)

        update_job(job_id, status="done", doc_id=doc_id, num_chunks=len(chunks))
        write_doc_metadata(doc_id, filename, len(chunks), document_type)
        logger.info("job.done job_id=%s chunks=%d", job_id, len(chunks))
    except Exception as exc:
        logger.exception("job.failed job_id=%s error=%s", job_id, exc)
        update_job(job_id, status="failed", error=str(exc))
