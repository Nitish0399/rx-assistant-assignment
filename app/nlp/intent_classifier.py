from typing import Optional
from uuid import UUID
import json

from openai import OpenAI, RateLimitError, APIError

from ..config import get_settings
from ..schemas.intent import IntentModel


class IntentClassifier:
    """
    Intent classifier backed exclusively by OpenAI.

    NOTE: Requires OPENAI_API_KEY to be set. If classification fails,
    a clear exception is raised so the API layer can surface it.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        if not self.settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY must be set for intent classification.")
        self._client: OpenAI = OpenAI(api_key=self.settings.openai_api_key)

    def classify(self, query: str, history: Optional[list[dict]] = None) -> IntentModel:
        try:
            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are an intent classifier for a Google Workspace orchestrator. "
                        "Given a user query (with optional prior turns), output a JSON object with keys: "
                        "`services` (non-empty array of 'gmail' | 'gcal' | 'drive'), "
                        "`intent` (string identifier), "
                        "`entities` (object with extracted entities like airline, attendee_email, dates), "
                        "`steps` (ordered list of high-level operations for the orchestrator). "
                        "Each step MUST be a short imperative phrase that clearly indicates the action type "
                        "and should normally contain verbs such as: search, find, fetch, retrieve, list, display, "
                        "draft, create, update, delete, send, move, share, cancel, confirm, schedule, reschedule. "
                        "When a step is about Gmail, Calendar, or Drive, mention that explicitly in the step text "
                        "(e.g. 'search Gmail for booking email', 'find calendar event for the flight', "
                        "'search Drive for agenda document') so tools can be selected correctly. "
                        "Always base your decision on the full conversation so far. "
                        "Only return valid JSON, no extra text."
                    ),
                },
            ]
            if history:
                messages.extend(history)
            messages.append({"role": "user", "content": query})

            response = self._client.chat.completions.create(
                model=self.settings.openai_chat_model,
                response_format={"type": "json_object"},
                messages=messages,
            )
            content = response.choices[0].message.content or "{}"
            parsed = json.loads(content)
            intent = IntentModel(**parsed)

            # Keep this generic: only enrich with the raw query to help agents,
            # and otherwise trust the LLM's structured output without
            # hard-coded query-specific rules.
            intent.entities.setdefault("query", query)

            return intent
        except RateLimitError as e:
            # Explicit error for quota/rate issues
            raise RuntimeError(
                "Intent classification failed due to OpenAI rate/quota limits. "
                "Please check your API plan and billing."
            ) from e
        except APIError as e:
            raise RuntimeError(f"Intent classification failed due to OpenAI API error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"Intent classification failed: {e}") from e

