from uuid import UUID

from fastapi import APIRouter, Depends

from celery_app import sync_user_data
from ..db import get_db
from ..models import SyncMetadata

router = APIRouter(tags=["sync"])


@router.post("/sync/trigger")
def trigger_sync(user_id: UUID):
    task = sync_user_data.delay(str(user_id))
    return {"status": "queued", "task_id": task.id}


@router.get("/sync/status")
def sync_status(user_id: UUID, db=Depends(get_db)):
    """
    Return last sync timestamps per service for a given user.
    """
    rows = (
        db.query(SyncMetadata)
        .filter(SyncMetadata.user_id == user_id)
        .all()
    )
    out = {row.service: row.last_synced_at for row in rows}
    return out

