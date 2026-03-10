from functools import lru_cache
from pydantic import AnyUrl
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    env: str = "local"

    # Core services
    database_url: str = "postgresql+psycopg2://user:password@localhost:5432/rx_assist"
    redis_url: str = "redis://localhost:6379/0"

    # LLM / embeddings
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    embedding_model: str = "text-embedding-3-small"
    openai_chat_model: str = "gpt-4o-mini"

    # Security / auth
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: AnyUrl | None = None

    # Orchestration
    max_parallel_tasks: int = 4
    redis_cache_ttl_seconds: int = 3600  # 1 hour for embeddings / intents

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

