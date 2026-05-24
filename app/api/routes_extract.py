from fastapi import APIRouter, HTTPException

from app.ingestion.job_manager import get_doc_chunks
from app.rag.chain import extraction_chain
from app.schemas.financial import ExtractRequest, ExtractResponse

router = APIRouter()

# ~10 k tokens worth of text; stays well within Groq's context limit.
_MAX_CONTEXT_CHARS = 40_000


@router.post("/extract", response_model=ExtractResponse)
def extract(req: ExtractRequest) -> ExtractResponse:
    chunks = get_doc_chunks(req.doc_id)
    if chunks is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {req.doc_id}")

    context = "\n\n".join(c.text for c in chunks)[:_MAX_CONTEXT_CHARS]
    result, log = extraction_chain(context, schema_type=req.schema_type)

    return ExtractResponse(
        doc_id=req.doc_id,
        extraction=result,
        prompt_tokens=log.prompt_tokens,
        completion_tokens=log.completion_tokens,
        latency_ms=log.latency_ms,
        cost_usd=log.cost_usd,
    )
