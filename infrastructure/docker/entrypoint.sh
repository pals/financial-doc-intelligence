#!/bin/bash
# entrypoint.sh — runs before uvicorn starts.
# If FAISS_S3_KEY_PREFIX is set, downloads the persisted index from S3 to
# FAISS_INDEX_PATH so the app can serve queries immediately on first request.
set -euo pipefail

if [[ -n "${FAISS_S3_KEY_PREFIX:-}" ]]; then
    INDEX_DIR="${FAISS_INDEX_PATH:-./data/faiss_index}"
    echo "[entrypoint] Fetching FAISS index from s3://${S3_BUCKET_NAME}/${FAISS_S3_KEY_PREFIX} → ${INDEX_DIR}"

    python - <<'PYEOF'
import os
import pathlib
import sys

import boto3
from botocore.exceptions import ClientError

bucket = os.environ["S3_BUCKET_NAME"]
prefix = os.environ["FAISS_S3_KEY_PREFIX"].rstrip("/")
index_dir = pathlib.Path(os.environ.get("FAISS_INDEX_PATH", "./data/faiss_index"))
index_dir.mkdir(parents=True, exist_ok=True)

s3 = boto3.client("s3")
for fname in ("index.faiss", "chunks.pkl"):
    try:
        s3.download_file(bucket, f"{prefix}/{fname}", str(index_dir / fname))
        print(f"[entrypoint]   {fname} ok")
    except ClientError as exc:
        code = exc.response["Error"]["Code"]
        print(f"[entrypoint]   {fname} not found in S3 ({code}) — starting with empty index")
        sys.exit(0)

print("[entrypoint] FAISS index ready.")
PYEOF
fi

exec "$@"
