from typing import Any, Dict

from sqlalchemy.orm import Session

from .base import BaseAgent


class GCalAgent(BaseAgent):
    """
    Placeholder Google Calendar agent.
    """

    def __init__(self, db: Session):
        super().__init__(db)

    def search(self, **kwargs) -> Dict[str, Any]:
        return {"summary": f"GCal search with filters {kwargs}"}

    def execute(self, **kwargs) -> Dict[str, Any]:
        return {"summary": f"GCal execute {kwargs.get('operation')} with {kwargs}"}

    def get_context(self, **kwargs) -> Dict[str, Any]:
        return {"summary": "GCal context not implemented"}

