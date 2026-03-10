from typing import Any, Dict, List
from uuid import UUID
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .base import BaseAgent
from ..google_client import get_user_credentials, build_calendar_service


class GCalAgent(BaseAgent):
    """
    Google Calendar agent backed by the Calendar API.
    """

    def __init__(self, db: Session):
        super().__init__(db)

    def _build_service(self, user_id: UUID):
        scopes = ["https://www.googleapis.com/auth/calendar.readonly"]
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
        Retrieve events in a time range (default: next 7 days).
        """
        service = self._build_service(user_id)
        if time_min is None:
            now = datetime.now(timezone.utc)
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

        return {
            "summary": f"Found {len(events)} calendar events",
            "events": events,
        }

    def execute(self, **kwargs) -> Dict[str, Any]:
        return {"summary": f"GCal execute {kwargs.get('operation')} not yet implemented"}

    def get_context(self, **kwargs) -> Dict[str, Any]:
        return {"summary": "GCal context not implemented"}

