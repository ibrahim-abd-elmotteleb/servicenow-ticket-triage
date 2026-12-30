"""Asks Gemini what to do with a ticket."""

import logging
from typing import Literal

from google import genai
from google.genai import types
from pydantic import BaseModel, Field, ValidationError

from config import Settings
from prompts import PROMPT_TEMPLATE

logger = logging.getLogger("triage")
TIMEOUT_MS = 60_000


class Decision(BaseModel):
    decision: Literal["respond", "ask", "escalate"]
    message: str = Field(min_length=1)


NEEDS_PERSON = Decision(
    decision="escalate",
    message="Automatic triage could not reach a decision. Please review this ticket.",
)


def ask_gemini(settings: Settings, short_description: str, description: str) -> Decision:
    """Return Gemini's decision, or pass the ticket to a person if the answer is unusable."""
    with genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(timeout=TIMEOUT_MS),
    ) as client:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=PROMPT_TEMPLATE.format(short_desc=short_description, desc=description),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=Decision,
            ),
        )
    try:
        return Decision.model_validate_json(response.text or "")
    except ValidationError:
        logger.warning("Gemini's answer did not match the expected format")
        return NEEDS_PERSON
