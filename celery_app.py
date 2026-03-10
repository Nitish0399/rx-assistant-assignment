from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

from celery import Celery
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import SyncMetadata, User, GmailCache, GCalCache, GDriveCache
from app.google_client import (
    get_user_credentials,
    build_gmail_service,
    build_calendar_service,
    build_drive_service,
)
from app.embedding import embed_texts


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

        # Fetch data from Google and populate caches with embeddings
        creds = get_user_credentials(db, user.id, [])

        # Gmail cache
        gmail_service = build_gmail_service(creds)
        gmail_resp = (
            gmail_service.users()
            .messages()
            .list(userId="me", maxResults=20)
            .execute()
        )
        gmail_messages = gmail_resp.get("messages", []) or []
        gmail_ids = [m["id"] for m in gmail_messages]
        gmail_texts = []
        gmail_meta = []
        for mid in gmail_ids:
            msg = (
                gmail_service.users()
                .messages()
                .get(userId="me", id=mid, format="metadata")
                .execute()
            )
            headers = {h["name"].lower(): h["value"] for h in msg.get("payload", {}).get("headers", [])}
            subject = headers.get("subject", "")
            snippet = msg.get("snippet", "")
            gmail_texts.append(f"{subject}\n{snippet}")
            gmail_meta.append((mid, subject, snippet))
        if gmail_texts:
            gmail_embs = embed_texts(gmail_texts)
            for (email_id, subject, snippet), emb in zip(gmail_meta, gmail_embs):
                row = (
                    db.query(GmailCache)
                    .filter(GmailCache.user_id == user.id, GmailCache.email_id == email_id)
                    .one_or_none()
                )
                if row is None:
                    row = GmailCache(
                        user_id=user.id,
                        email_id=email_id,
                        subject=subject,
                        body_preview=snippet,
                        embedding=emb,
                    )
                    db.add(row)
                else:
                    row.subject = subject
                    row.body_preview = snippet
                    row.embedding = emb

        # Calendar cache (next 7 days)
        cal_service = build_calendar_service(creds)
        now = datetime.utcnow()
        time_min = now.isoformat() + "Z"
        time_max = (now.replace(microsecond=0) + timedelta(days=7)).isoformat() + "Z"
        cal_resp = (
            cal_service.events()
            .list(
                calendarId="primary",
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy="startTime",
                maxResults=20,
            )
            .execute()
        )
        events = cal_resp.get("items", []) or []
        cal_texts = []
        cal_meta = []
        for ev in events:
            title = ev.get("summary", "")
            desc = ev.get("description", "") or ""
            cal_texts.append(f"{title}\n{desc}")
            start = ev.get("start", {}).get("dateTime") or ev.get("start", {}).get("date")
            end = ev.get("end", {}).get("dateTime") or ev.get("end", {}).get("date")
            cal_meta.append((ev.get("id"), title, desc, start, end))
        if cal_texts:
            cal_embs = embed_texts(cal_texts)
            for (event_id, title, desc, start, end), emb in zip(cal_meta, cal_embs):
                row = (
                    db.query(GCalCache)
                    .filter(GCalCache.user_id == user.id, GCalCache.event_id == event_id)
                    .one_or_none()
                )
                if row is None:
                    row = GCalCache(
                        user_id=user.id,
                        event_id=event_id,
                        title=title,
                        description=desc,
                        start_time=start,
                        end_time=end,
                        embedding=emb,
                    )
                    db.add(row)
                else:
                    row.title = title
                    row.description = desc
                    row.start_time = start
                    row.end_time = end
                    row.embedding = emb

        # Drive cache
        drive_service = build_drive_service(creds)
        drive_resp = (
            drive_service.files()
            .list(
                q="mimeType != 'application/vnd.google-apps.folder'",
                spaces="drive",
                fields="files(id, name, mimeType, modifiedTime)",
                pageSize=20,
            )
            .execute()
        )
        files = drive_resp.get("files", []) or []
        drive_texts = [f["name"] for f in files]
        drive_embs = embed_texts(drive_texts) if drive_texts else []
        for file, emb in zip(files, drive_embs):
            row = (
                db.query(GDriveCache)
                .filter(GDriveCache.user_id == user.id, GDriveCache.file_id == file["id"])
                .one_or_none()
            )
            if row is None:
                row = GDriveCache(
                    user_id=user.id,
                    file_id=file["id"],
                    name=file.get("name"),
                    mime_type=file.get("mimeType"),
                    modified_at=file.get("modifiedTime"),
                    embedding=emb,
                )
                db.add(row)
            else:
                row.name = file.get("name")
                row.mime_type = file.get("mimeType")
                row.modified_at = file.get("modifiedTime")
                row.embedding = emb

        _update_sync_metadata(db, user.id)
        db.commit()
        return f"scheduled sync for user {user_id}"
    finally:
        db.close()


