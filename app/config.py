from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Groq
    groq_api_key: SecretStr

    # AWS
    aws_region: str = "us-east-1"
    s3_bucket_name: str
    dynamodb_table: str

    # API authentication
    api_key: SecretStr

    # Logging
    log_level: str = "INFO"

    # FAISS
    faiss_index_path: str = "./data/faiss_index"

    # Chunking
    chunk_size: int = 1000
    chunk_overlap: int = 200


@lru_cache
def get_settings() -> Settings:
    return Settings()
