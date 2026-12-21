import json
import logging
import re
from typing import Optional

from openai import OpenAI, OpenAIError
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.lead import LeadCategory, LeadCreate, LLMClassification

logger = logging.getLogger(__name__)

client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key=settings.GROQ_API_KEY,
    timeout=20.0,
    max_retries=0,  # we do our own retries so we can feed errors back to the model
)

MODEL = "openai/gpt-oss-20b"
MAX_ATTEMPTS = 3

# Used when the LLM never gives valid output. Confidence 0 so the
# human-review step (next task) will always pick these up.
FALLBACK = LLMClassification(
    category=LeadCategory.COLD,
    reply="Thank you for reaching out. Our team will review your message and get back to you soon.",
    confidence=0.0,
)

RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "lead_classification",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": ["Hot", "Warm", "Cold"]},
                "reply": {"type": "string"},
                "confidence": {"type": "number"},
            },
            "required": ["category", "reply", "confidence"],
            "additionalProperties": False,
        },
    },
}


def parse_classification(content: Optional[str]) -> LLMClassification:
    """Turn raw LLM text into a validated LLMClassification.

    Raises ValueError (includes pydantic ValidationError and JSONDecodeError)
    if the text is empty, not JSON, or does not match the schema.
    """
    if not content or not content.strip():
        raise ValueError("empty response")

    text = content.strip()
    # Models sometimes wrap JSON in ```json fences or add a sentence around it.
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    elif not text.startswith("{"):
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]

    data = json.loads(text)  # JSONDecodeError is a ValueError
    return LLMClassification.model_validate(data)  # ValidationError is a ValueError


class LeadService:
    @staticmethod
    def _build_prompt(lead: LeadCreate) -> str:
        return f"""
        Analyze this lead and classify it as exactly 'Hot', 'Warm', or 'Cold'.
        Also generate a short, personalized reply, and give a confidence score
        between 0.0 and 1.0 for how sure you are about the category.

        Lead Name: {lead.name}
        Message: {lead.message}
        Source: {lead.source}

        Return ONLY a valid JSON object with exactly three keys:
        "category" (Hot, Warm or Cold), "reply" (string), "confidence" (number 0 to 1).
        Do not include any markdown, backticks, or extra text.
        """

    @staticmethod
    def _call_llm(messages: list, use_schema: bool) -> Optional[str]:
        kwargs = {"model": MODEL, "messages": messages, "temperature": 0}
        if use_schema:
            kwargs["response_format"] = RESPONSE_FORMAT
        response = client.chat.completions.create(**kwargs)
        return response.choices[0].message.content

    @staticmethod
    def classify_lead(lead: LeadCreate) -> tuple[LLMClassification, bool]:
        """Return (classification, used_fallback). Never raises on bad LLM output."""
        messages = [{"role": "user", "content": LeadService._build_prompt(lead)}]
        use_schema = True

        for attempt in range(1, MAX_ATTEMPTS + 1):
            content = None
            try:
                content = LeadService._call_llm(messages, use_schema)
                return parse_classification(content), False
            except ValueError as e:
                logger.warning("Attempt %d: invalid LLM output (%s)", attempt, e)
                # Tell the model what was wrong so the retry can fix it.
                messages = messages[:1] + [
                    {"role": "assistant", "content": content or ""},
                    {
                        "role": "user",
                        "content": f"That output was invalid: {e}. "
                        'Return ONLY JSON with keys "category", "reply", "confidence".',
                    },
                ]
            except OpenAIError as e:
                logger.warning("Attempt %d: LLM API error (%s)", attempt, e)
                # If the model/endpoint rejects response_format, retry without it.
                use_schema = False

        logger.error("LLM output invalid after %d attempts; using fallback", MAX_ATTEMPTS)
        return FALLBACK, True