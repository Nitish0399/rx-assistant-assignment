from typing import Any, Dict, List
from uuid import UUID
import base64
from email.message import EmailMessage

from sqlalchemy.orm import Session

from .base import BaseAgent
from ..google_client import get_user_credentials, build_gmail_service
from ..models import GmailCache
from ..embedding import embed_texts


class GmailAgent(BaseAgent):
    """
    Gmail agent backed by the Gmail API.
    """

    def __init__(self, db: Session):
        super().__init__(db)

    def _build_service(self, user_id: UUID):
        # Use the same Gmail scope that was granted during OAuth
        scopes = ["https://www.googleapis.com/auth/gmail.modify"]
        creds = get_user_credentials(self.db, user_id, scopes)
        return build_gmail_service(creds)

    def search(self, user_id: UUID, query: str | None = None, **kwargs) -> Dict[str, Any]:
        """
        Semantic Gmail search using pgvector cache, with API fallback.
        """
        # Build a text query from best available info: explicit query, q param, or entity values.
        q_text = query or kwargs.get("q")
        if not q_text and kwargs:
            q_text = " ".join(str(v) for v in kwargs.values() if v is not None)

        # Try vector search in gmail_cache first
        if q_text:
            try:
                vec = embed_texts([q_text])[0]
                cached = (
                    self.db.query(GmailCache)
                    .filter(GmailCache.user_id == user_id)
                    .order_by(GmailCache.embedding.cosine_distance(vec))
                    .limit(10)
                    .all()
                )
                if cached:
                    return {
                        "summary": f"Found {len(cached)} cached Gmail messages (semantic search)",
                        "cached_results": [
                            {
                                "email_id": row.email_id,
                                "subject": row.subject,
                                "body_preview": row.body_preview,
                                "received_at": row.received_at,
                            }
                            for row in cached
                        ],
                    }
            except Exception:
                # Fall through to live API if vector search fails
                pass

        # Fallback: live Gmail search via API
        service = self._build_service(user_id)
        q = q_text or ""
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
            "summary": f"Found {len(message_ids)} Gmail messages (live API)",
            "message_ids": message_ids,
            "messages": messages,
        }

    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Generic real Gmail action: send an email to the user
        (their own inbox) describing the operation we executed.

        This is intentionally simple and not query-specific: we
        just summarize the high-level operation and entities.
        """
        operation: str = kwargs.get("operation", "")
        user_id: UUID = kwargs["user_id"]

        service = self._build_service(user_id)

        # Build a simple RFC 2822 email
        msg = EmailMessage()
        msg["To"] = "me"
        msg["From"] = "me"
        msg["Subject"] = f"Workspace agent action: {operation}"

        entities = {k: v for k, v in kwargs.items() if k not in {"operation", "user_id", "now"}}
        body_lines = [
            "Your workspace agent executed the following high-level operation:",
            "",
            f"  {operation}",
        ]
        if entities:
            body_lines.append("")
            body_lines.append("With context/entities:")
            for k, v in entities.items():
                body_lines.append(f"  - {k}: {v}")

        msg.set_content("\n".join(body_lines))

        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")

        try:
            sent = (
                service.users()
                .messages()
                .send(userId="me", body={"raw": raw})
                .execute()
            )
            return {
                "summary": f"Sent Gmail message describing operation: {operation}",
                "message_id": sent.get("id"),
            }
        except Exception as exc:
            return {
                "summary": f"Failed to send Gmail message for operation: {operation}",
                "error": str(exc),
            }

    def get_context(self, **kwargs) -> Dict[str, Any]:
        return {"summary": "Gmail context not implemented"}

