from fastapi import APIRouter, HTTPException

from app.ingestion.job_manager import get_doc_chunks
from app.rag.chain import summarize_chain
from app.schemas.responses import SummarizeRequest, SummarizeResponse

router = APIRouter()

_MAX_CONTEXT_CHARS = 40_000


def _extract_risk_flags(summary: str) -> list[str]:
    """Pull ⚠️-prefixed lines out of the LLM summary as structured risk flags."""
    flags = []
    for line in summary.splitlines():
        stripped = line.strip()
        if stripped.startswith("⚠️"):
            flags.append(stripped.lstrip("⚠️").strip(" •-"))
    return flags


@router.post("/summarize", response_model=SummarizeResponse)
def summarize(req: SummarizeRequest) -> SummarizeResponse:
    chunks = get_doc_chunks(req.doc_id)
    if chunks is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {req.doc_id}")

    context = "\n\n".join(c.text for c in chunks)[:_MAX_CONTEXT_CHARS]
    summary, log = summarize_chain(context, mode=req.mode)

    return SummarizeResponse(
        doc_id=req.doc_id,
        summary=summary,
        risk_flags=_extract_risk_flags(summary),
        prompt_tokens=log.prompt_tokens,
        completion_tokens=log.completion_tokens,
        latency_ms=log.latency_ms,
        cost_usd=log.cost_usd,
    )
