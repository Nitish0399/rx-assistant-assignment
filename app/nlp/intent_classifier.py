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

    def classify(self, query: str, conversation_id: Optional[UUID]) -> IntentModel:
        try:
            response = self._client.chat.completions.create(
                model="gpt-4o-mini",
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an intent classifier for a Google Workspace orchestrator. "
                            "Given a user query, output a JSON object with keys: "
                            "`services` (array of 'gmail' | 'gcal' | 'drive'), "
                            "`intent` (string identifier), "
                            "`entities` (object with extracted entities like airline, attendee_email, dates), "
                            "`steps` (ordered list of high-level operations for the orchestrator). "
                            "Only return valid JSON, no extra text."
                        ),
                    },
                    {
                        "role": "user",
                        "content": query,
                    },
                ],
            )
            content = response.choices[0].message.content or "{}"
            parsed = json.loads(content)
            return IntentModel(**parsed)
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

