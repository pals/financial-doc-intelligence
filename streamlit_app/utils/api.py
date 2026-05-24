import time

import requests
import streamlit as st


def _headers() -> dict[str, str]:
    key = st.session_state.get("api_key", "")
    return {"X-API-Key": key} if key else {}


def _base() -> str:
    return st.session_state.get("api_base", "http://localhost:8000")


def get_health() -> dict:
    try:
        r = requests.get(f"{_base()}/health", headers=_headers(), timeout=5)
        return r.json() if r.ok else {}
    except Exception:
        return {}


def ingest_document(file_bytes: bytes, filename: str) -> dict:
    r = requests.post(
        f"{_base()}/ingest",
        files={"file": (filename, file_bytes, "application/pdf")},
        headers=_headers(),
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def get_status(job_id: str) -> dict:
    r = requests.get(f"{_base()}/status/{job_id}", headers=_headers(), timeout=10)
    r.raise_for_status()
    return r.json()


def poll_until_done(job_id: str, max_wait: int = 120) -> dict:
    deadline = time.time() + max_wait
    while time.time() < deadline:
        status = get_status(job_id)
        if status["status"] in ("done", "failed"):
            return status
        time.sleep(2)
    return get_status(job_id)


def query_document(doc_id: str, question: str) -> dict:
    r = requests.post(
        f"{_base()}/query",
        json={"doc_id": doc_id, "question": question},
        headers=_headers(),
        timeout=60,
    )
    r.raise_for_status()
    return r.json()


def extract_document(doc_id: str, schema_type: str = "pl") -> dict:
    r = requests.post(
        f"{_base()}/extract",
        json={"doc_id": doc_id, "schema_type": schema_type},
        headers=_headers(),
        timeout=60,
    )
    r.raise_for_status()
    return r.json()


def summarize_document(doc_id: str, mode: str = "executive") -> dict:
    r = requests.post(
        f"{_base()}/summarize",
        json={"doc_id": doc_id, "mode": mode},
        headers=_headers(),
        timeout=90,
    )
    r.raise_for_status()
    return r.json()
