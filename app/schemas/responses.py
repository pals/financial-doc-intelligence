from pydantic import BaseModel


class QueryRequest(BaseModel):
    doc_id: str
    question: str


class QueryResponse(BaseModel):
    doc_id: str
    question: str
    answer: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    cost_usd: float


class SummarizeRequest(BaseModel):
    doc_id: str
    mode: str = "executive"


class SummarizeResponse(BaseModel):
    doc_id: str
    summary: str
    risk_flags: list[str]
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    cost_usd: float


class HealthResponse(BaseModel):
    status: str
    index_size: int
    dynamodb_table: str
    faiss_index_path: str
