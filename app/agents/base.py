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
        Simple dispatcher that maps planner operation names onto higher-level
        agent methods. We treat 'search-like' operations as read/search, and
        creation/mutation operations as executes.
        """
        op_lower = operation.lower()
        if any(word in op_lower for word in ["search", "find", "fetch", "retrieve", "list", "display"]):
            return self.search(**params)
        if any(word in op_lower for word in ["draft", "create", "update", "delete", "send", "move", "share"]):
            return self.execute(operation=operation, **params)
        return {"summary": f"no-op for {operation}"}

