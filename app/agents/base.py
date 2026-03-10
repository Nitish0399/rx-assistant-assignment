from abc import ABC, abstractmethod
from typing import Any, Dict

from sqlalchemy.orm import Session


class BaseAgent(ABC):
    def __init__(self, db: Session):
        self.db = db

    @abstractmethod
    def search(self, **kwargs) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def execute(self, **kwargs) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def get_context(self, **kwargs) -> Dict[str, Any]:
        raise NotImplementedError

    def dispatch(self, operation: str, params: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Simple dispatcher that maps planner operation names onto
        higher-level agent methods. For the assignment, we only
        simulate work and focus on orchestration behavior.
        """
        if "search" in operation or "find" in operation:
            result = self.search(**params)
        elif "draft" in operation or "create" in operation or "update" in operation or "delete" in operation:
            result = self.execute(operation=operation, **params)
        else:
            result = {"summary": f"no-op for {operation}"}
        return result

