from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile

from app.ingestion.job_manager import ingest_document
from app.schemas.documents import IngestResponse, StatusResponse
from app.utils.dynamo import create_job, get_job

router = APIRouter()


@router.post("/ingest", response_model=IngestResponse)
async def ingest(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
) -> IngestResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    job_id = create_job(file.filename)
    background_tasks.add_task(ingest_document, job_id, file_bytes, file.filename)

    return IngestResponse(job_id=job_id, status="queued", message="Ingestion job queued")


@router.get("/status/{job_id}", response_model=StatusResponse)
def get_status(job_id: str) -> StatusResponse:
    item = get_job(job_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")

    return StatusResponse(
        job_id=item["job_id"],
        status=item["status"],
        doc_id=item.get("doc_id"),
        source_file=item.get("source_file"),
        num_chunks=int(item["num_chunks"]) if item.get("num_chunks") is not None else None,
        error=item.get("error"),
        created_at=item.get("created_at"),
        updated_at=item.get("updated_at"),
    )
