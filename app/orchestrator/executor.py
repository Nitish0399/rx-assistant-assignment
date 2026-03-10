from collections import defaultdict
from typing import Any, Dict, List
from uuid import UUID
import json

from sqlalchemy.orm import Session
from openai import OpenAI, APIError, RateLimitError

from .planner import ExecutionPlan, PlanStep
from ..agents.gmail import GmailAgent
from ..agents.gcal import GCalAgent
from ..agents.drive import DriveAgent
from ..schemas.intent import IntentModel
from ..config import get_settings


class ServiceOrchestrator:
    """
    Executes a plan across service agents with simple parallelism semantics.
    """

    def __init__(self, db: Session):
        self.db = db
        self.gmail = GmailAgent(db=db)
        self.gcal = GCalAgent(db=db)
        self.drive = DriveAgent(db=db)
        settings = get_settings()
        self._llm_client: OpenAI | None = (
            OpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None
        )

    def execute_plan(self, plan: ExecutionPlan, intent: IntentModel, user_id: UUID) -> Dict[str, Any]:
        context: Dict[str, Any] = {}
        results_by_step: Dict[str, Any] = {}

        # Naive level-by-level execution based on dependencies
        remaining: Dict[str, PlanStep] = {step.id: step for step in plan.steps}
        while remaining:
            ready_steps: List[PlanStep] = [
                step
                for step in remaining.values()
                if all(dep in results_by_step for dep in step.depends_on)
            ]

            if not ready_steps:
                # cyclic or invalid dependencies; break to avoid infinite loop
                break

            for step in ready_steps:
                agent = self._get_agent(step.service)
                # Always include user_id so agents can reach Google APIs
                params = dict(step.params)
                params.setdefault("user_id", user_id)
                result = agent.dispatch(operation=step.operation, params=params, context=context)
                results_by_step[step.id] = result
                context[step.id] = result
                remaining.pop(step.id, None)

        return context

    def _get_agent(self, service: str):
        if service == "gmail":
            return self.gmail
        if service == "gcal":
            return self.gcal
        if service == "drive":
            return self.drive
        raise ValueError(f"Unknown service: {service}")

    def synthesize_response(self, intent: IntentModel, context: Dict[str, Any]) -> str:
        """
        Response synthesizer. Prefer an LLM-backed summary using the
        execution trace, with a deterministic template fallback.
        """
        # Try LLM-based synthesis if configured
        if self._llm_client is not None:
            try:
                trace = {
                    "intent": intent.model_dump(),
                    "actions": context,
                }
                resp = self._llm_client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are an assistant that summarizes what actions were "
                                "taken across Gmail, Google Calendar, and Google Drive "
                                "for a user's request. Be concise and clear, and refer "
                                "to specific emails/events/files when possible."
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                "Given the following structured intent and execution trace, "
                                "explain to the user what you did and what you found.\n\n"
                                f"{json.dumps(trace, indent=2)}"
                            ),
                        },
                    ],
                )
                content = resp.choices[0].message.content
                if content:
                    return content
            except (APIError, RateLimitError, Exception):
                # Fall back to deterministic formatting below
                pass

        # Fallback: simple deterministic summary
        intent_name = intent.intent
        entities = intent.entities
        summary_lines = [f"Intent: {intent_name}", f"Entities: {entities}", "Actions:"]
        for step_id, result in context.items():
            summary_lines.append(f"- {step_id}: {result.get('summary', 'completed')}")
        return "\n".join(summary_lines)

