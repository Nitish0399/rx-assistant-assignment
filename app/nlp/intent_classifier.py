from typing import Optional
from uuid import UUID
import json

from openai import OpenAI

from ..config import get_settings
from ..schemas.intent import IntentModel


class IntentClassifier:
    """
    Intent classifier backed exclusively by OpenAI.

    NOTE: Requires OPENAI_API_KEY to be set. If classification fails,
    an exception will be raised rather than falling back to heuristics.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        if not self.settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY must be set for intent classification.")
        self._client: OpenAI = OpenAI(api_key=self.settings.openai_api_key)

    def classify(self, query: str, conversation_id: Optional[UUID]) -> IntentModel:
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

        # Let Pydantic enforce and normalize the structure.
        # If the model is missing required fields, validation will raise.
        return IntentModel(**parsed)

