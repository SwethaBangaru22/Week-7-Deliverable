from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven settings. Values are read from env vars or a local .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Shared secret the web app sends in `x-api-key`. Empty = auth disabled (local dev only).
    parser_api_key: str = ""
    # Max resume size accepted by /parse, in bytes.
    max_upload_bytes: int = 10 * 1024 * 1024
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimensions: int = 384  # must match EMBEDDING_DIMENSIONS in apps/web/lib/db/schema.ts


@lru_cache
def get_settings() -> Settings:
    return Settings()
