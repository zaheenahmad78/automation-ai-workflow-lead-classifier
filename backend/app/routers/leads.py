import json
import os
import uuid
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from app.schemas.lead import LeadCreate, LeadResponse, LLMClassification
from app.services.lead_service import LeadService

router = APIRouter(prefix="/api/v1/leads", tags=["Leads"])

JSON_FILE = Path("leads.json")
CONFIDENCE_THRESHOLD = 0.7


def require_api_key(x_api_key: str = Header(default="")):
    expected = os.getenv("ADMIN_API_KEY", "dev-secret")
    if x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


def _load_leads():
    p = Path(JSON_FILE)
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


def _save_leads(data):
    p = Path(JSON_FILE)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _next_id(data):
    return max((item.get("id", 0) for item in data), default=0) + 1


def _to_response(item):
    return {
        "id": item["id"],
        "name": item["name"],
        "email": item["email"],
        "message": item["message"],
        "source": item.get("source", ""),
        "phone": item.get("phone"),
        "category": item.get("category") or item.get("classification") or "Cold",
        "reply": item.get("reply") or item.get("suggested_reply") or "",
        "confidence": item.get("confidence"),
        "fallback": item.get("fallback", False),
        "needs_review": item.get("needs_review", False),
        "review_status": item.get("review_status", "auto"),
        "thread_id": item.get("thread_id"),
    }


@router.post("/", response_model=LeadResponse)
def create_lead(lead: LeadCreate):
    result, used_fallback = LeadService.classify_lead(lead)
    needs_review = bool(used_fallback or result.confidence < CONFIDENCE_THRESHOLD)
    review_status = "pending" if needs_review else "auto"

    data = _load_leads()
    new_lead = {
        "id": _next_id(data),
        "name": lead.name,
        "email": lead.email,
        "message": lead.message,
        "source": lead.source,
        "phone": lead.phone,
        "category": result.category.value,
        "reply": result.reply,
        "confidence": result.confidence,
        "fallback": used_fallback,
        "needs_review": needs_review,
        "review_status": review_status,
        "thread_id": str(uuid.uuid4()) if needs_review else None,
    }
    data.append(new_lead)
    _save_leads(data)
    return _to_response(new_lead)


@router.get("/", response_model=list[LeadResponse], dependencies=[Depends(require_api_key)])
def get_all_leads():
    return [_to_response(item) for item in _load_leads()]


@router.get("/pending-review", response_model=list[LeadResponse], dependencies=[Depends(require_api_key)])
def get_pending_reviews():
    return [_to_response(item) for item in _load_leads() if item.get("needs_review") is True]


class ReviewDecision(BaseModel):
    action: Literal["approve", "edit", "reject"]
    category: Optional[str] = None
    reply: Optional[str] = None
    confidence: Optional[float] = None


@router.post("/{lead_id}/review", response_model=LeadResponse, dependencies=[Depends(require_api_key)])
def review_lead(lead_id: int, decision: ReviewDecision):
    data = _load_leads()
    lead = next((item for item in data if item["id"] == lead_id), None)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if not lead.get("needs_review"):
        raise HTTPException(status_code=400, detail="Lead is not pending review")

    if decision.action == "edit":
        if not decision.category or not decision.reply:
            raise HTTPException(status_code=400, detail="edit ke liye category aur reply dono chahiye")
        validated = LLMClassification(
            category=decision.category,
            reply=decision.reply,
            confidence=decision.confidence if decision.confidence is not None else (lead.get("confidence") or 0.0),
        )
        lead["category"] = validated.category.value
        lead["reply"] = validated.reply
        lead["confidence"] = validated.confidence
        lead["review_status"] = "edited"
    elif decision.action == "approve":
        lead["review_status"] = "approved"
    elif decision.action == "reject":
        lead["review_status"] = "rejected"

    lead["needs_review"] = False
    _save_leads(data)
    return _to_response(lead)