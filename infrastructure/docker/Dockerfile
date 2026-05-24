# ── Stage 1: deps ──────────────────────────────────────────────────────────────
# Install all Python deps and pre-download the embedding model so the final
# image is fully self-contained (no network calls at container start).
FROM python:3.11-slim AS deps

WORKDIR /build

# gcc/g++ are needed to compile native extensions (faiss, tiktoken, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        g++ \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Install into an isolated venv so we can copy the whole tree into the final stage.
RUN python -m venv /venv \
    && /venv/bin/pip install --no-cache-dir --upgrade pip \
    && /venv/bin/pip install --no-cache-dir -r requirements.txt

# Pre-download all-MiniLM-L6-v2 into a pinned directory.
# HF_HOME controls where HuggingFace Hub stores its cache.
ENV HF_HOME=/build/hf_cache
RUN /venv/bin/python -c \
    "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"


# ── Stage 2: runtime ───────────────────────────────────────────────────────────
FROM python:3.11-slim

# libgomp1 — OpenMP runtime required by faiss-cpu
# curl    — used by the HEALTHCHECK
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgomp1 \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Copy the entire venv (packages + scripts) from builder
COPY --from=deps /venv /venv
ENV PATH="/venv/bin:$PATH"

# Non-root user (uid 1000)
RUN useradd --create-home --uid 1000 --shell /bin/bash appuser

# Copy HuggingFace model cache and transfer ownership before switching user.
# Subsequent container starts won't need internet access for embeddings.
COPY --from=deps /build/hf_cache /home/appuser/.cache/huggingface
RUN chown -R appuser:appuser /home/appuser/.cache

WORKDIR /app

COPY app/ ./app/

# Entrypoint: pulls the FAISS index from S3 then execs the server command.
COPY infrastructure/docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# FAISS index directory — entrypoint populates this from S3 before app starts.
RUN mkdir -p data/faiss_index && chown -R appuser:appuser /app

USER appuser

ENV HF_HOME=/home/appuser/.cache/huggingface \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE 8000

# start-period covers model load time at first import (SentenceTransformer init)
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

ENTRYPOINT ["/entrypoint.sh"]
# Single worker is required: _stores dict lives in-process; multiple workers
# would each maintain separate document indices, breaking cross-request state.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
