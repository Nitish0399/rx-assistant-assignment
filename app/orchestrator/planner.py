from dataclasses import dataclass, field
from typing import Dict, List, Any

from ..schemas.intent import IntentModel


@dataclass
class PlanStep:
    id: str
    service: str
    operation: str
    params: Dict[str, Any] = field(default_factory=dict)
    depends_on: List[str] = field(default_factory=list)


@dataclass
class ExecutionPlan:
    steps: List[PlanStep]


class QueryPlanner:
    """
    Very lightweight planner that converts structured intent into
    an execution plan with explicit dependencies.
    """

    def build_plan(self, intent: IntentModel) -> ExecutionPlan:
        services = intent.services
        steps_def = intent.steps

        steps: List[PlanStep] = []
        for idx, step_name in enumerate(steps_def):
            service = self._infer_service_for_step(step_name, services)
            depends_on = self._infer_dependencies(step_name, steps_def[:idx])
            steps.append(
                PlanStep(
                    id=f"step_{idx}",
                    service=service,
                    operation=step_name,
                    params=intent.entities,
                    depends_on=depends_on,
                )
            )

        return ExecutionPlan(steps=steps)

    @staticmethod
    def _infer_service_for_step(step_name: str, services: List[str]) -> str:
        if "gmail" in step_name or "email" in step_name:
            return "gmail"
        if "calendar" in step_name or "event" in step_name or "gcal" in step_name:
            return "gcal"
        if "drive" in step_name or "file" in step_name or "document" in step_name:
            return "drive"
        # Fallback: first declared service
        return services[0] if services else "gmail"

    @staticmethod
    def _infer_dependencies(step_name: str, previous_steps: List[str]) -> List[str]:
        """
        Simple heuristics for dependencies: assume later steps depend on earlier
        search/context-building steps.
        """
        deps: List[str] = []
        if "draft" in step_name or "create" in step_name or "update" in step_name:
            # depend on all previous search steps
            for idx, prev in enumerate(previous_steps):
                if "search" in prev or "find" in prev:
                    deps.append(f"step_{idx}")
        return deps

