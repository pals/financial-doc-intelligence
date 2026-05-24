from fastapi import APIRouter, HTTPException

from app.ingestion.job_manager import get_doc_store
from app.rag.chain import query_chain
from app.schemas.responses import QueryRequest, QueryResponse

router = APIRouter()


@router.post("/query", response_model=QueryResponse)
def query(req: QueryRequest) -> QueryResponse:
    store = get_doc_store(req.doc_id)
    if store is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {req.doc_id}")

    results = store.similarity_search(req.question, k=5)
    chunks = [chunk for chunk, _ in results]

    answer, log = query_chain(req.question, chunks)

    return QueryResponse(
        doc_id=req.doc_id,
        question=req.question,
        answer=answer,
        prompt_tokens=log.prompt_tokens,
        completion_tokens=log.completion_tokens,
        latency_ms=log.latency_ms,
        cost_usd=log.cost_usd,
    )
