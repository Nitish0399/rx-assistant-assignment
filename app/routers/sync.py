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
    Return last sync status per service for a given user.
    """
    rows = (
        db.query(SyncMetadata)
        .filter(SyncMetadata.user_id == user_id)
        .all()
    )
    services = ["gmail", "gcal", "gdrive"]
    indexed = {row.service: row for row in rows}
    resp = {}
    for svc in services:
        row = indexed.get(svc)
        if row is None or row.last_synced_at is None:
            resp[svc] = {
                "status": "never",
                "last_synced_at": None,
            }
        else:
            resp[svc] = {
                "status": "ok",
                "last_synced_at": row.last_synced_at,
            }
    return resp

