from __future__ import annotations

from celery import Celery

from app.config import get_settings


settings = get_settings()

celery = Celery(
    "workspace_orchestrator",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


@celery.task
def sync_user_data(user_id: str) -> str:
    """
    Background task that would call Gmail / GCal / Drive APIs,
    compute embeddings, and persist into pgvector-backed tables.
    """
    # Real implementation would:
    # - fetch new emails/events/files for user_id
    # - call app.embedding.embed_texts()
    # - upsert into gmail_cache/gcal_cache/gdrive_cache
    return f"scheduled sync for user {user_id}"

