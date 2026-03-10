from typing import Any, Dict, List

from pydantic import BaseModel, Field


class IntentModel(BaseModel):
    services: List[str] = Field(..., description="Services involved: gmail | gcal | drive")
    intent: str = Field(..., description="Canonical intent identifier, e.g. cancel_flight")
    entities: Dict[str, Any] = Field(default_factory=dict, description="Extracted entities")
    steps: List[str] = Field(
        ...,
        description="Ordered list of high-level operations for the orchestrator",
    )

