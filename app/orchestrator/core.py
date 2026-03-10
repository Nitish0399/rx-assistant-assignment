from dataclasses import dataclass
from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from ..nlp.intent_classifier import IntentClassifier
from ..schemas.intent import IntentModel
from ..orchestrator.planner import QueryPlanner
from ..orchestrator.executor import ServiceOrchestrator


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
        # 1) Classify intent
        intent = self.intent_classifier.classify(query=query, conversation_id=conversation_id)

        # 2) Build execution plan (DAG)
        plan = self.planner.build_plan(intent=intent)

        # 3) Execute plan across agents
        orchestration_ctx = self.service_orchestrator.execute_plan(plan=plan, intent=intent, user_id=user_id)

        # 4) Synthesize natural language response
        response_text = self.service_orchestrator.synthesize_response(
            intent=intent,
            context=orchestration_ctx,
        )

        return OrchestrationResult(
            response_text=response_text,
            actions_taken=orchestration_ctx,
            intent=intent,
        )

