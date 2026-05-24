class DocumentNotFoundError(Exception):
    def __init__(self, doc_id: str) -> None:
        self.doc_id = doc_id
        super().__init__(f"Document not found: {doc_id}")


class JobNotFoundError(Exception):
    def __init__(self, job_id: str) -> None:
        self.job_id = job_id
        super().__init__(f"Job not found: {job_id}")


class IngestionError(Exception):
    """Raised when document ingestion fails."""


class ExtractionError(Exception):
    """Raised when LLM extraction fails."""
