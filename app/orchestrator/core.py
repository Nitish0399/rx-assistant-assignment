from dataclasses import dataclass
from typing import Any, Dict, Optional
from uuid import UUID
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..nlp.intent_classifier import IntentClassifier
from ..schemas.intent import IntentModel
from ..orchestrator.planner import QueryPlanner
from ..orchestrator.executor import ServiceOrchestrator
from ..models import Conversation


@dataclass
class OrchestrationResult:
    response_text: str
    actions_taken: Dict[str, Any]
    intent: Optional[IntentModel] = None


class Orchestrator:
    """
    High-level façade that wires together intent classification,
    planning, service orchestration, and response synthesis.
    """

    def __init__(self, db: Session):
        self.db = db
        self.intent_classifier = IntentClassifier()
        self.planner = QueryPlanner()
        self.service_orchestrator = ServiceOrchestrator(db=db)

    def handle_query(self, query: str, user_id: UUID, conversation_id: Optional[UUID]) -> OrchestrationResult:
        # Shared temporal context for the whole orchestration
        now = datetime.now(timezone.utc)

        # Build conversation history (last few turns) for this user/thread
        history_messages: list[dict] = []
        q = (
            self.db.query(Conversation)
            .filter(Conversation.user_id == user_id)
            .order_by(Conversation.created_at.asc())
        )
        rows = q.all()
        # If a conversation_id is provided, logically treat it as a thread id stored in intent['thread_id']
        if conversation_id:
            thread_id = str(conversation_id)
            rows = [r for r in rows if (r.intent or {}).get("thread_id") == thread_id]
        # Take last N turns
        for convo in rows[-5:]:
            history_messages.append({"role": "user", "content": convo.query})
            if convo.response:
                history_messages.append({"role": "assistant", "content": convo.response})

        # 1) Classify intent (with conversation context)
        intent = self.intent_classifier.classify(query=query, history=history_messages)

        # 2) Build execution plan (DAG)
        plan = self.planner.build_plan(intent=intent)

        # 3) Execute plan across agents
        orchestration_ctx = self.service_orchestrator.execute_plan(
            plan=plan,
            intent=intent,
            user_id=user_id,
            now=now,
        )

        # 4) Synthesize natural language response
        response_text = self.service_orchestrator.synthesize_response(
            intent=intent,
            context=orchestration_ctx,
        )

        result = OrchestrationResult(
            response_text=response_text,
            actions_taken=orchestration_ctx,
            intent=intent,
        )

        # Persist conversation context for this user and thread (if provided)
        intent_payload = intent.model_dump()
        if conversation_id:
            intent_payload.setdefault("thread_id", str(conversation_id))
        convo = Conversation(
            user_id=user_id,
            query=query,
            intent=intent_payload,
            response=response_text,
        )
        self.db.add(convo)
        self.db.commit()

        return result

