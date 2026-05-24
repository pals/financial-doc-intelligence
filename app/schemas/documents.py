from typing import Literal

from pydantic import BaseModel

JobStatus = Literal["queued", "processing", "done", "failed"]


class IngestResponse(BaseModel):
    job_id: str
    status: JobStatus
    message: str


class StatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    doc_id: str | None = None
    source_file: str | None = None
    num_chunks: int | None = None
    error: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
