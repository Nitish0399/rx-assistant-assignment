from typing import Any, Dict, List
from uuid import UUID

from sqlalchemy.orm import Session

from .base import BaseAgent
from ..google_client import get_user_credentials, build_drive_service
from ..models import GDriveCache
from ..embedding import embed_texts


class DriveAgent(BaseAgent):
    """
    Google Drive agent backed by the Drive API.
    """

    def __init__(self, db: Session):
        super().__init__(db)

    def _build_service(self, user_id: UUID):
        # Use the same Drive scope that was granted during OAuth
        # drive.file allows creating and reading files created or opened
        # with this app, which is sufficient for this agent.
        scopes = ["https://www.googleapis.com/auth/drive.file"]
        creds = get_user_credentials(self.db, user_id, scopes)
        return build_drive_service(creds)

    def search(self, user_id: UUID, query: str | None = None, **kwargs) -> Dict[str, Any]:
        """
        Semantic Drive search using pgvector cache, with API fallback.
        """
        q_text = query or kwargs.get("q")

        if q_text:
            try:
                vec = embed_texts([q_text])[0]
                cached = (
                    self.db.query(GDriveCache)
                    .filter(GDriveCache.user_id == user_id)
                    .order_by(GDriveCache.embedding.cosine_distance(vec))
                    .limit(20)
                    .all()
                )
                if cached:
                    return {
                        "summary": f"Found {len(cached)} cached Drive files (semantic search)",
                        "cached_results": [
                            {
                                "file_id": row.file_id,
                                "name": row.name,
                                "mime_type": row.mime_type,
                                "modified_at": row.modified_at,
                            }
                            for row in cached
                        ],
                    }
            except Exception:
                pass

        # Fallback: live API search
        service = self._build_service(user_id)
        q = q_text or "mimeType != 'application/vnd.google-apps.folder'"
        resp = (
            service.files()
            .list(
                q=q,
                spaces="drive",
                fields="files(id, name, mimeType, modifiedTime)",
                pageSize=20,
            )
            .execute()
        )
        files: List[Dict[str, Any]] = resp.get("files", [])

        return {
            "summary": f"Found {len(files)} Drive files (live API)",
            "files": files,
        }

    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Generic real Drive action: create a simple Google Docs file that
        reflects the requested operation and entities.

        We keep this generic and avoid query-specific branching: we infer
        a reasonable document name from entities like client/topic/date,
        and create a Docs file in the user's Drive.
        """
        operation: str = kwargs.get("operation", "")
        user_id: UUID = kwargs["user_id"]

        client = kwargs.get("client")
        topic = kwargs.get("topic")
        date = kwargs.get("date")

        if client and topic:
            name = f"{topic.title()} - {client}"
        elif topic:
            name = topic.title()
        elif client and date:
            name = f"Notes for {client} on {date}"
        elif client:
            name = f"Notes for {client}"
        else:
            name = "Workspace agent document"

        service = self._build_service(user_id)
        file_body: Dict[str, Any] = {
            "name": name,
            "mimeType": "application/vnd.google-apps.document",
        }

        try:
            created = (
                service.files()
                .create(body=file_body, fields="id, name, mimeType, modifiedTime, webViewLink")
                .execute()
            )
            return {
                "summary": f"Created Drive document '{created.get('name')}' for operation: {operation}",
                "file_id": created.get("id"),
                "name": created.get("name"),
                "mime_type": created.get("mimeType"),
                "modified_at": created.get("modifiedTime"),
                "web_view_link": created.get("webViewLink"),
            }
        except Exception as exc:
            return {
                "summary": f"Failed to create Drive document for operation: {operation}",
                "error": str(exc),
            }

    def get_context(self, **kwargs) -> Dict[str, Any]:
        return {"summary": "Drive context not implemented"}

