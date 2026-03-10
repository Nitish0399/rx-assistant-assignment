from typing import Any, Dict, List
from uuid import UUID

from sqlalchemy.orm import Session

from .base import BaseAgent
from ..google_client import get_user_credentials, build_gmail_service


class GmailAgent(BaseAgent):
    """
    Gmail agent backed by the Gmail API.
    """

    def __init__(self, db: Session):
        super().__init__(db)

    def _build_service(self, user_id: UUID):
        scopes = ["https://www.googleapis.com/auth/gmail.readonly"]
        creds = get_user_credentials(self.db, user_id, scopes)
        return build_gmail_service(creds)

    def search(self, user_id: UUID, query: str | None = None, **kwargs) -> Dict[str, Any]:
        """
        Perform a Gmail search using the Gmail API.
        """
        service = self._build_service(user_id)
        q = query or kwargs.get("q") or ""
        resp = (
            service.users()
            .messages()
            .list(userId="me", q=q, maxResults=10)
            .execute()
        )
        message_ids: List[str] = [m["id"] for m in resp.get("messages", [])] if resp.get("messages") else []

        messages: List[Dict[str, Any]] = []
        for mid in message_ids:
            msg = (
                service.users()
                .messages()
                .get(userId="me", id=mid, format="metadata")
                .execute()
            )
            messages.append(msg)

        return {
            "summary": f"Found {len(message_ids)} Gmail messages",
            "message_ids": message_ids,
            "messages": messages,
        }

    def execute(self, **kwargs) -> Dict[str, Any]:
        return {"summary": f"Gmail execute {kwargs.get('operation')} not yet implemented"}

    def get_context(self, **kwargs) -> Dict[str, Any]:
        return {"summary": "Gmail context not implemented"}

