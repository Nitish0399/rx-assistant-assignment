from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..orchestrator.core import Orchestrator
from ..db import get_db


router = APIRouter(tags=["query"])


class QueryRequest(BaseModel):
    query: str
    user_id: UUID
    conversation_id: UUID | None = None


class QueryResponse(BaseModel):
    response: str
    actions_taken: dict
    intent: dict | None = None


@router.post("/query", response_model=QueryResponse)
def handle_query(payload: QueryRequest, db=Depends(get_db)):
    orchestrator = Orchestrator(db=db)
    try:
        result = orchestrator.handle_query(
            query=payload.query,
            user_id=payload.user_id,
            conversation_id=payload.conversation_id,
        )
    except RuntimeError as e:
        # Surface classifier/LLM errors (e.g. rate limits) cleanly to the client
        raise HTTPException(status_code=502, detail=str(e))

    return QueryResponse(
        response=result.response_text,
        actions_taken=result.actions_taken,
        intent=result.intent.model_dump() if result.intent is not None else None,
    )

