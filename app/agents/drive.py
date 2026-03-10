from typing import Any, Dict, List
from uuid import UUID

from sqlalchemy.orm import Session

from .base import BaseAgent
from ..google_client import get_user_credentials, build_drive_service


class DriveAgent(BaseAgent):
    """
    Google Drive agent backed by the Drive API.
    """

    def __init__(self, db: Session):
        super().__init__(db)

    def _build_service(self, user_id: UUID):
        scopes = ["https://www.googleapis.com/auth/drive.readonly"]
        creds = get_user_credentials(self.db, user_id, scopes)
        return build_drive_service(creds)

    def search(self, user_id: UUID, query: str | None = None, **kwargs) -> Dict[str, Any]:
        """
        Search Drive files using a basic query.
        """
        service = self._build_service(user_id)

        q = query or kwargs.get("q") or "mimeType != 'application/vnd.google-apps.folder'"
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
            "summary": f"Found {len(files)} Drive files",
            "files": files,
        }

    def execute(self, **kwargs) -> Dict[str, Any]:
        return {"summary": f"Drive execute {kwargs.get('operation')} not yet implemented"}

    def get_context(self, **kwargs) -> Dict[str, Any]:
        return {"summary": "Drive context not implemented"}

