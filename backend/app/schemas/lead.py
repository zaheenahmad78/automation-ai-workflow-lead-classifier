from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LeadCategory(str, Enum):
    HOT = "Hot"
    WARM = "Warm"
    COLD = "Cold"


class LeadCreate(BaseModel):
    name: str
    email: EmailStr
    message: str
    source: str
    # n8n workflow already sends this; accept it instead of silently dropping it
    phone: Optional[str] = None


class LLMClassification(BaseModel):
    """Exactly what we expect the LLM to return. Anything else is rejected."""

    model_config = ConfigDict(extra="forbid")

    category: LeadCategory
    reply: str = Field(min_length=1, max_length=1000)
    confidence: float = Field(ge=0.0, le=1.0)


class LeadResponse(LeadCreate):
    id: int
    category: LeadCategory
    reply: str
    # Optional so old records in leads.json (no confidence) still load.
    confidence: Optional[float] = None
    # True when the LLM output could not be validated and a safe default was used.
    fallback: bool = False
    needs_review: bool = False
    review_status: str = "auto"
    thread_id: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)