import pickle
import tempfile
from pathlib import Path

import boto3
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from app.ingestion.chunker import DocumentChunk

_EMBEDDING_MODEL = "all-MiniLM-L6-v2"
_DIM = 384  # all-MiniLM-L6-v2 output dimension

# Loaded once at import time to avoid reloading on every request
_ST_MODEL = SentenceTransformer(_EMBEDDING_MODEL)


class FAISSVectorStore:
    def __init__(self) -> None:
        self._index: faiss.IndexFlatL2 = faiss.IndexFlatL2(_DIM)
        self._chunks: list[DocumentChunk] = []

    # ── Embedding ──────────────────────────────────────────────────────────────

    def _embed(self, texts: list[str]) -> np.ndarray:
        return _ST_MODEL.encode(texts, convert_to_numpy=True).astype(np.float32)

    # ── Core operations ────────────────────────────────────────────────────────

    def add_documents(self, chunks: list[DocumentChunk]) -> None:
        if not chunks:
            return
        embeddings = self._embed([c.text for c in chunks])
        self._index.add(embeddings)
        self._chunks.extend(chunks)

    def similarity_search(
        self, query: str, k: int = 5
    ) -> list[tuple[DocumentChunk, float]]:
        if self._index.ntotal == 0:
            return []
        k = min(k, self._index.ntotal)
        query_vec = self._embed([query])
        distances, indices = self._index.search(query_vec, k)
        return [
            (self._chunks[idx], float(dist))
            for dist, idx in zip(distances[0], indices[0])
            if 0 <= idx < len(self._chunks)
        ]

    # ── Persistence: local disk ────────────────────────────────────────────────

    def save_to_disk(self, path: str | Path) -> None:
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(path / "index.faiss"))
        with open(path / "chunks.pkl", "wb") as f:
            pickle.dump(self._chunks, f)

    @classmethod
    def load_from_disk(cls, path: str | Path) -> "FAISSVectorStore":
        path = Path(path)
        store = cls()
        store._index = faiss.read_index(str(path / "index.faiss"))
        with open(path / "chunks.pkl", "rb") as f:
            store._chunks = pickle.load(f)
        return store

    # ── Persistence: S3 ───────────────────────────────────────────────────────

    def save_to_s3(self, bucket: str, key_prefix: str) -> None:
        s3 = boto3.client("s3")
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            self.save_to_disk(tmp)
            for filename in ("index.faiss", "chunks.pkl"):
                s3.upload_file(
                    str(tmp / filename), bucket, f"{key_prefix}/{filename}"
                )

    @classmethod
    def load_from_s3(cls, bucket: str, key_prefix: str) -> "FAISSVectorStore":
        s3 = boto3.client("s3")
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            for filename in ("index.faiss", "chunks.pkl"):
                s3.download_file(
                    bucket, f"{key_prefix}/{filename}", str(tmp / filename)
                )
            return cls.load_from_disk(tmp)

    # ── Info ───────────────────────────────────────────────────────────────────

    @property
    def num_documents(self) -> int:
        return self._index.ntotal
