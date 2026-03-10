from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..orchestrator.core import Orchestrator
from ..db import get_db


router = APIRouter(tags=["query"])


class QueryRequest(BaseModel):
    query: str
    conversation_id: UUID | None = None


class QueryResponse(BaseModel):
    response: str
    actions_taken: dict
    intent: dict | None = None


@router.post("/query", response_model=QueryResponse)
def handle_query(payload: QueryRequest, db=Depends(get_db)):
    orchestrator = Orchestrator(db=db)
    result = orchestrator.handle_query(
        query=payload.query,
        conversation_id=payload.conversation_id,
    )
    return QueryResponse(
        response=result.response_text,
        actions_taken=result.actions_taken,
        intent=result.intent,
    )

