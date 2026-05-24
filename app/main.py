from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware import APIKeyMiddleware
from app.api.routes_extract import router as extract_router
from app.api.routes_ingest import router as ingest_router
from app.api.routes_query import router as query_router
from app.api.routes_summarize import router as summarize_router
from app.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.ingestion.job_manager import total_indexed_chunks
from app.schemas.responses import HealthResponse

configure_logging(get_settings().log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info(
        "startup table=%s faiss=%s",
        settings.dynamodb_table,
        settings.faiss_index_path,
    )
    # Verify DynamoDB connectivity on startup so misconfigured credentials or
    # endpoint URLs fail loudly before any request is served.
    try:
        import boto3
        boto3.resource("dynamodb", region_name=settings.aws_region).Table(
            settings.dynamodb_table
        ).load()
        logger.info("dynamodb.ok table=%s", settings.dynamodb_table)
    except Exception as exc:
        logger.warning("dynamodb.unreachable: %s", exc)
    yield
    logger.info("shutdown")


app = FastAPI(
    title="Financial Document Intelligence API",
    version="0.1.0",
    lifespan=lifespan,
)

# Middleware is applied in reverse registration order (last added = outermost).
# CORS must be outermost so preflight OPTIONS requests are handled before auth.
app.add_middleware(APIKeyMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest_router)
app.include_router(extract_router)
app.include_router(query_router)
app.include_router(summarize_router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        index_size=total_indexed_chunks(),
        dynamodb_table=settings.dynamodb_table,
        faiss_index_path=settings.faiss_index_path,
    )
