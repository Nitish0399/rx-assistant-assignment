from typing import Any, Dict, List
from uuid import UUID
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .base import BaseAgent
from ..google_client import get_user_credentials, build_calendar_service
from ..models import GCalCache
from ..embedding import embed_texts


class GCalAgent(BaseAgent):
    """
    Google Calendar agent backed by the Calendar API.
    """

    def __init__(self, db: Session):
        super().__init__(db)

    def _build_service(self, user_id: UUID):
        # Use the same Calendar scope that was granted during OAuth
        scopes = ["https://www.googleapis.com/auth/calendar"]
        creds = get_user_credentials(self.db, user_id, scopes)
        return build_calendar_service(creds)

    def search(
        self,
        user_id: UUID,
        time_min: datetime | None = None,
        time_max: datetime | None = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Semantic calendar search using pgvector cache, with API fallback.
        """
        q_text: str | None = kwargs.get("query")
        if not q_text and kwargs:
            q_text = " ".join(str(v) for v in kwargs.values() if v is not None)

        # Try vector search in gcal_cache first when a query text is provided
        if q_text:
            try:
                vec = embed_texts([q_text])[0]
                cached = (
                    self.db.query(GCalCache)
                    .filter(GCalCache.user_id == user_id)
                    .order_by(GCalCache.embedding.cosine_distance(vec))
                    .limit(20)
                    .all()
                )
                if cached:
                    return {
                        "summary": f"Found {len(cached)} cached calendar events (semantic search)",
                        "cached_results": [
                            {
                                "event_id": row.event_id,
                                "title": row.title,
                                "description": row.description,
                                "start_time": row.start_time,
                                "end_time": row.end_time,
                            }
                            for row in cached
                        ],
                    }
            except Exception:
                pass

        # Fallback: live API search by time range (default next 7 days)
        service = self._build_service(user_id)
        if time_min is None:
            # Use 'now' from params when available for better temporal reasoning
            now = kwargs.get("now") or datetime.now(timezone.utc)
            q_lower = (q_text or "").lower()
            if "next week" in q_lower:
                # Next 7 days from now
                time_min = now
                time_max = now + timedelta(days=7)
            elif "tomorrow" in q_lower:
                start = now + timedelta(days=1)
                time_min = start.replace(hour=0, minute=0, second=0, microsecond=0)
                time_max = time_min + timedelta(days=1)
            elif "next tuesday" in q_lower:
                # Find next Tuesday (weekday=1)
                days_ahead = (1 - now.weekday() + 7) % 7 or 7
                start = now + timedelta(days=days_ahead)
                time_min = start.replace(hour=0, minute=0, second=0, microsecond=0)
                time_max = time_min + timedelta(days=1)
            else:
                time_min = now
                time_max = now + timedelta(days=7)

        events_result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=time_min.isoformat(),
                timeMax=time_max.isoformat(),
                singleEvents=True,
                orderBy="startTime",
                maxResults=20,
            )
            .execute()
        )
        events: List[Dict[str, Any]] = events_result.get("items", [])

        # If we have a query text (e.g., airline name), filter events containing it
        if q_text:
            q_lower = q_text.lower()
            events = [
                ev
                for ev in events
                if q_lower in (ev.get("summary", "") or "").lower()
                or q_lower in (ev.get("description", "") or "").lower()
            ]

        return {
            "summary": f"Found {len(events)} calendar events (live API)",
            "events": events,
        }

    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Generic real Calendar action: create a simple event on the
        user's primary calendar that reflects the requested operation.

        We keep this generic and avoid query-specific branching: we
        just use the operation text and, when available, the shared
        'now' timestamp and entities like client/date.
        """
        operation: str = kwargs.get("operation", "")
        user_id: UUID = kwargs["user_id"]
        now: datetime = kwargs.get("now") or datetime.now(timezone.utc)

        client = kwargs.get("client")
        topic = kwargs.get("topic")
        date = kwargs.get("date")
        time_str = kwargs.get("time")

        # Derive a more human-friendly title from entities when available.
        if client and topic:
            title = f"Meeting with {client} – {topic}"
        elif client:
            title = f"Meeting with {client}"
        elif topic:
            title = topic
        else:
            title = "Workspace agent meeting"

        # Description can preserve the original query plus structured fields.
        base_desc = kwargs.get("query") or "Created by workspace agent."
        extra_bits = []
        if date:
            extra_bits.append(f"Date: {date}")
        if time_str:
            extra_bits.append(f"Time: {time_str}")
        if client:
            extra_bits.append(f"Client: {client}")
        if topic:
            extra_bits.append(f"Topic: {topic}")
        if extra_bits:
            description = base_desc + "\n\n" + "\n".join(extra_bits)
        else:
            description = base_desc

        start_time = now + timedelta(minutes=5)
        end_time = start_time + timedelta(hours=1)

        event_body: Dict[str, Any] = {
            "summary": title,
            "description": description,
            "start": {
                "dateTime": start_time.isoformat(),
                "timeZone": "UTC",
            },
            "end": {
                "dateTime": end_time.isoformat(),
                "timeZone": "UTC",
            },
        }

        service = self._build_service(user_id)
        try:
            created = (
                service.events()
                .insert(calendarId="primary", body=event_body)
                .execute()
            )
            return {
                "summary": f"Created calendar event for operation: {operation}",
                "event_id": created.get("id"),
                "html_link": created.get("htmlLink"),
            }
        except Exception as exc:
            return {
                "summary": f"Failed to create calendar event for operation: {operation}",
                "error": str(exc),
            }

    def get_context(self, **kwargs) -> Dict[str, Any]:
        return {"summary": "GCal context not implemented"}

