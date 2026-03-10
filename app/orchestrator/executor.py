from collections import defaultdict
from typing import Any, Dict, List
from uuid import UUID
from datetime import datetime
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
        self._settings = settings
        self._llm_client: OpenAI | None = (
            OpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None
        )

    def execute_plan(
        self,
        plan: ExecutionPlan,
        intent: IntentModel,
        user_id: UUID,
        now: datetime,
    ) -> Dict[str, Any]:
        context: Dict[str, Any] = {"now": now}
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
                # Execute each high-level plan step through a small ReAct-style
                # loop where the LLM can choose which concrete tool to call.
                result = self._run_react_step(
                    step=step,
                    intent=intent,
                    user_id=user_id,
                    now=now,
                    context=context,
                )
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

    def _tool_specifications(self) -> List[Dict[str, Any]]:
        """
        Tool definitions exposed to the LLM for ReAct-style execution.
        These wrap the existing Gmail / GCal / Drive agents so that all
        semantic embedding search stays in the same flow.
        """
        return [
            {
                "type": "function",
                "function": {
                    "name": "gmail_search",
                    "description": "Search Gmail using hybrid semantic + keyword search.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Free-text email query."},
                        },
                        "required": [],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "gmail_execute",
                    "description": "Perform a Gmail action (e.g., send a summary email about an operation).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "operation": {
                                "type": "string",
                                "description": "High-level operation description, e.g. 'cancel the identified flight booking'.",
                            },
                        },
                        "required": ["operation"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "gcal_search",
                    "description": "Search Google Calendar events using hybrid semantic + time-range search.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Free-text description of events to find (e.g. airline name, meeting topic).",
                            },
                        },
                        "required": [],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "gcal_execute",
                    "description": "Create a calendar event that reflects the requested operation.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "operation": {
                                "type": "string",
                                "description": "High-level operation description, e.g. 'schedule the meeting with Acme Corp'.",
                            },
                        },
                        "required": ["operation"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "drive_search",
                    "description": "Search Google Drive using hybrid semantic + keyword search.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Free-text file query (e.g. 'out-of-office doc', 'proposal PDF').",
                            },
                        },
                        "required": [],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "drive_execute",
                    "description": "Create a Google Drive document that reflects the requested operation.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "operation": {
                                "type": "string",
                                "description": "High-level operation description, e.g. 'create a new Google Drive document titled ...'.",
                            },
                        },
                        "required": ["operation"],
                    },
                },
            },
        ]

    def _run_react_step(
        self,
        step: PlanStep,
        intent: IntentModel,
        user_id: UUID,
        now: datetime,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Execute a single plan step using a ReAct-style loop where the LLM
        can choose among Gmail / GCal / Drive tools. The underlying tools
        delegate to the existing agents, preserving the embedding search.
        """
        if self._llm_client is None:
            # Fallback: direct agent dispatch if no LLM client configured.
            agent = self._get_agent(step.service)
            params = dict(step.params)
            params.setdefault("user_id", user_id)
            params.setdefault("now", now)
            return agent.dispatch(operation=step.operation, params=params, context=context)

        tools = self._tool_specifications()

        # Summarize existing context without dumping embeddings.
        lightweight_ctx = {
            k: v.get("summary") if isinstance(v, dict) else str(v)
            for k, v in context.items()
            if k != "now"
        }

        messages: List[Dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are a ReAct-style agent that can call tools for Gmail, "
                    "Google Calendar, and Google Drive to carry out high-level steps "
                    "in an orchestration plan. Use tools when they will help you, "
                    "and stop once the current step is reasonably completed."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Current high-level step:\n"
                    f"{step.operation}\n\n"
                    "Structured intent:\n"
                    f"{json.dumps(intent.model_dump(), indent=2)}\n\n"
                    "Previous steps (summaries only):\n"
                    f"{json.dumps(lightweight_ctx, indent=2)}"
                ),
            },
        ]

        tool_results: List[Dict[str, Any]] = []

        for _ in range(4):  # small bound to avoid runaway loops
            resp = self._llm_client.chat.completions.create(
                model=self._settings.openai_chat_model,
                messages=messages,
                tools=tools,
                tool_choice="auto",
            )
            msg = resp.choices[0].message

            # If there are tool calls, execute them and append results.
            if msg.tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "tool_calls": msg.tool_calls,
                    }
                )
                for tool_call in msg.tool_calls:
                    name = tool_call.function.name
                    arguments = tool_call.function.arguments or "{}"
                    try:
                        args = json.loads(arguments)
                    except Exception:
                        args = {}

                    if name == "gmail_search":
                        result = self.gmail.search(user_id=user_id, **args)
                    elif name == "gmail_execute":
                        params = dict(step.params)
                        params.update(args)
                        params.setdefault("user_id", user_id)
                        params.setdefault("now", now)
                        result = self.gmail.execute(**params)
                    elif name == "gcal_search":
                        result = self.gcal.search(user_id=user_id, now=now, **args)
                    elif name == "gcal_execute":
                        params = dict(step.params)
                        params.update(args)
                        params.setdefault("user_id", user_id)
                        params.setdefault("now", now)
                        result = self.gcal.execute(**params)
                    elif name == "drive_search":
                        result = self.drive.search(user_id=user_id, **args)
                    elif name == "drive_execute":
                        params = dict(step.params)
                        params.update(args)
                        params.setdefault("user_id", user_id)
                        params.setdefault("now", now)
                        result = self.drive.execute(**params)
                    else:
                        result = {"summary": f"Unknown tool {name}"}

                    tool_results.append({"tool": name, "result": result})

                    # Ensure tool result is JSON-serializable before sending back
                    # to the LLM as a tool message.
                    safe_result = json.loads(json.dumps(result, default=str))
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": name,
                            "content": json.dumps(safe_result),
                        }
                    )
                continue

            # No tool calls: treat the assistant message as the final summary for this step.
            final_summary = msg.content or f"Completed step: {step.operation}"
            return {
                "summary": final_summary,
                "tools_used": tool_results,
            }

        # If we exit the loop without a natural-language conclusion, just return tool results.
        return {
            "summary": f"Completed step via tools for: {step.operation}",
            "tools_used": tool_results,
        }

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
            # Skip non-dict context entries like the shared 'now' timestamp
            if not isinstance(result, dict):
                continue
            summary_lines.append(f"- {step_id}: {result.get('summary', 'completed')}")
        return "\n".join(summary_lines)

