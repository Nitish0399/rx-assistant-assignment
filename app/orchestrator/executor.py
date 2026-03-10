from collections import defaultdict
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from .planner import ExecutionPlan, PlanStep
from ..agents.gmail import GmailAgent
from ..agents.gcal import GCalAgent
from ..agents.drive import DriveAgent
from ..schemas.intent import IntentModel


class ServiceOrchestrator:
    """
    Executes a plan across service agents with simple parallelism semantics.
    """

    def __init__(self, db: Session):
        self.db = db
        self.gmail = GmailAgent(db=db)
        self.gcal = GCalAgent(db=db)
        self.drive = DriveAgent(db=db)

    def execute_plan(self, plan: ExecutionPlan, intent: IntentModel) -> Dict[str, Any]:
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
                result = agent.dispatch(operation=step.operation, params=step.params, context=context)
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
        Very lightweight template-based response synthesizer.
        In a real system this would call an LLM with the execution trace.
        """
        intent_name = intent.intent
        entities = intent.entities

        # For the assignment we keep this simple but deterministic.
        summary_lines = [f"Intent: {intent_name}", f"Entities: {entities}", "Actions:"]
        for step_id, result in context.items():
            summary_lines.append(f"- {step_id}: {result.get('summary', 'completed')}")

        return "\n".join(summary_lines)

