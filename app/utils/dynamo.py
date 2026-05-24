import uuid
from datetime import datetime, timezone
from typing import Any

import boto3

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Single-table design: all entity types share the same `job_id` PK attribute.
# Prefixes keep item types non-overlapping:
#   Jobs:      plain UUID          (no prefix — backward compat)
#   Documents: "DOC#<doc_id>"
#   Prompts:   "PROMPT#<name>#<version>"
_DOC_PREFIX = "DOC#"
_PROMPT_PREFIX = "PROMPT#"


def _table():
    settings = get_settings()
    ddb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return ddb.Table(settings.dynamodb_table)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _update(pk: str, **fields: Any) -> None:
    """Generic attribute update on any item keyed by job_id."""
    fields["updated_at"] = _now()
    # Alias every attribute name to avoid DynamoDB reserved-word collisions.
    update_expr = "SET " + ", ".join(f"#{k} = :{k}" for k in fields)
    _table().update_item(
        Key={"job_id": pk},
        UpdateExpression=update_expr,
        ExpressionAttributeNames={f"#{k}": k for k in fields},
        ExpressionAttributeValues={f":{k}": v for k, v in fields.items()},
    )


# ── Job tracking ───────────────────────────────────────────────────────────────

def create_job(source_file: str) -> str:
    """Create a new ingestion job record and return its job_id."""
    job_id = str(uuid.uuid4())
    now = _now()
    _table().put_item(Item={
        "job_id": job_id,
        "status": "queued",
        "source_file": source_file,
        "created_at": now,
        "updated_at": now,
    })
    logger.info("job.created job_id=%s file=%s", job_id, source_file)
    return job_id


def update_job(job_id: str, **fields: Any) -> None:
    """Update arbitrary fields on an existing job record."""
    _update(job_id, **fields)


def get_job(job_id: str) -> dict | None:
    """Return the full job item or None."""
    return _table().get_item(Key={"job_id": job_id}).get("Item")


def write_job_status(
    job_id: str,
    status: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Upsert job status and merge any extra metadata fields in one call."""
    fields: dict[str, Any] = {"status": status}
    if metadata:
        fields.update(metadata)
    _update(job_id, **fields)
    logger.info("job.status job_id=%s status=%s", job_id, status)


def get_job_status(job_id: str) -> dict | None:
    """Return the job item (status + metadata) or None if not found."""
    return get_job(job_id)


# ── Document metadata ──────────────────────────────────────────────────────────

def write_doc_metadata(
    doc_id: str,
    filename: str,
    chunk_count: int,
    doc_type: str,
) -> None:
    """Persist a stable doc-level metadata record keyed by doc_id."""
    now = _now()
    _table().put_item(Item={
        "job_id": f"{_DOC_PREFIX}{doc_id}",
        "doc_id": doc_id,
        "filename": filename,
        "chunk_count": chunk_count,
        "doc_type": doc_type,
        "created_at": now,
        "updated_at": now,
    })
    logger.info("doc.metadata doc_id=%s filename=%s chunks=%d", doc_id, filename, chunk_count)


def get_doc_metadata(doc_id: str) -> dict | None:
    """Return doc metadata (without the internal PK field) or None."""
    item = _table().get_item(Key={"job_id": f"{_DOC_PREFIX}{doc_id}"}).get("Item")
    if item is None:
        return None
    return {k: v for k, v in item.items() if k != "job_id"}


# ── Prompt versioning ──────────────────────────────────────────────────────────

def write_prompt_version(prompt_name: str, version: str, content: str) -> None:
    """Store a versioned prompt template for LLMOps tracking."""
    _table().put_item(Item={
        "job_id": f"{_PROMPT_PREFIX}{prompt_name}#{version}",
        "prompt_name": prompt_name,
        "version": version,
        "content": content,
        "created_at": _now(),
    })
    logger.info("prompt.version name=%s version=%s", prompt_name, version)


def get_prompt_version(prompt_name: str, version: str) -> dict | None:
    """Return a stored prompt version or None."""
    item = _table().get_item(
        Key={"job_id": f"{_PROMPT_PREFIX}{prompt_name}#{version}"}
    ).get("Item")
    if item is None:
        return None
    return {k: v for k, v in item.items() if k != "job_id"}
