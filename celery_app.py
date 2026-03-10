from __future__ import annotations

from datetime import datetime
from uuid import UUID

from celery import Celery
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import SyncMetadata, User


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


def _update_sync_metadata(db: Session, user_id: UUID) -> None:
    """
    Upsert last_synced_at for all workspace services for a given user.
    """
    now = datetime.utcnow()
    for service in ["gmail", "gcal", "gdrive"]:
        row = (
            db.query(SyncMetadata)
            .filter(SyncMetadata.user_id == user_id, SyncMetadata.service == service)
            .one_or_none()
        )
        if row is None:
            row = SyncMetadata(user_id=user_id, service=service, last_synced_at=now)
            db.add(row)
        else:
            row.last_synced_at = now


@celery.task
def sync_user_data(user_id: str) -> str:
    """
    Background task that would call Gmail / GCal / Drive APIs,
    compute embeddings, and persist into pgvector-backed tables.

    For this assignment implementation, we focus on updating sync
    metadata so that /sync/status reflects the last successful sync
    per service.
    """
    db: Session = SessionLocal()
    try:
        # Only update sync metadata if the user exists to avoid FK errors
        user = db.query(User).filter(User.id == UUID(user_id)).one_or_none()
        if user is None:
            return f"skipped sync for unknown user {user_id}"

        # Real implementation would:
        # - fetch new emails/events/files for user_id
        # - call app.embedding.embed_texts()
        # - upsert into gmail_cache/gcal_cache/gdrive_cache
        _update_sync_metadata(db, user.id)
        db.commit()
        return f"scheduled sync for user {user_id}"
    finally:
        db.close()


