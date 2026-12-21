"""Tests for validated LLM output. The LLM is mocked, so no API key or network needed."""
import os

os.environ.setdefault("GROQ_API_KEY", "test-key")

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers import leads as leads_router
from app.schemas.lead import LeadCategory, LeadCreate
from app.services import lead_service
from app.services.lead_service import FALLBACK, LeadService, parse_classification

GOOD = '{"category": "Hot", "reply": "We will call you today.", "confidence": 0.93}'

LEAD = LeadCreate(name="A", email="a@example.com", message="buy now", source="web")


@pytest.fixture
def fake_llm(monkeypatch):
    """Make the LLM return the given outputs in order; records call count."""

    def install(outputs):
        calls = {"n": 0}

        def fake(messages, use_schema):
            out = outputs[min(calls["n"], len(outputs) - 1)]
            calls["n"] += 1
            if isinstance(out, Exception):
                raise out
            return out

        monkeypatch.setattr(LeadService, "_call_llm", staticmethod(fake))
        return calls

    return install


# ---- parse_classification ----

def test_parse_valid():
    r = parse_classification(GOOD)
    assert r.category == LeadCategory.HOT and r.confidence == 0.93


def test_parse_markdown_fenced():
    assert parse_classification(f"```json\n{GOOD}\n```").category == LeadCategory.HOT


def test_parse_json_with_surrounding_text():
    assert parse_classification(f"Sure! Here you go: {GOOD} Hope it helps").reply


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "",
        "not json at all",
        '{"category": "Hot"',  # truncated
        '{"category": "Lukewarm", "reply": "x", "confidence": 0.5}',  # bad enum
        '{"category": "Hot", "reply": "", "confidence": 0.5}',  # empty reply
        '{"category": "Hot", "reply": "x"}',  # missing confidence
        '{"category": "Hot", "reply": "x", "confidence": 1.7}',  # out of range
        '{"category": "Hot", "reply": "x", "confidence": 0.5, "extra": 1}',  # extra key
    ],
)
def test_parse_rejects_bad_output(bad):
    with pytest.raises(ValueError):
        parse_classification(bad)


# ---- classify_lead: retry + fallback ----

def test_valid_first_try(fake_llm):
    calls = fake_llm([GOOD])
    result, fallback = LeadService.classify_lead(LEAD)
    assert not fallback and calls["n"] == 1 and result.category == LeadCategory.HOT


def test_retries_then_succeeds(fake_llm):
    calls = fake_llm(["garbage", GOOD])
    result, fallback = LeadService.classify_lead(LEAD)
    assert not fallback and calls["n"] == 2 and result.reply


def test_falls_back_after_max_attempts(fake_llm):
    calls = fake_llm(["garbage"])
    result, fallback = LeadService.classify_lead(LEAD)
    assert fallback and calls["n"] == lead_service.MAX_ATTEMPTS
    assert result == FALLBACK and result.confidence == 0.0


def test_api_error_does_not_crash(fake_llm):
    from openai import OpenAIError

    fake_llm([OpenAIError("boom")])
    result, fallback = LeadService.classify_lead(LEAD)
    assert fallback and result == FALLBACK


# ---- endpoint: bad LLM output must not become a 500 ----

def test_endpoint_survives_bad_llm_output(fake_llm, tmp_path, monkeypatch):
    monkeypatch.setattr(leads_router, "JSON_FILE", str(tmp_path / "leads.json"))
    fake_llm(["not json"])
    r = TestClient(app).post(
        "/api/v1/leads/",
        json={"name": "T", "email": "t@example.com", "message": "hi", "source": "web"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["category"] == "Cold" and body["fallback"] is True and body["confidence"] == 0.0


def test_endpoint_returns_confidence(fake_llm, tmp_path, monkeypatch):
    monkeypatch.setattr(leads_router, "JSON_FILE", str(tmp_path / "leads.json"))
    fake_llm([GOOD])
    r = TestClient(app).post(
        "/api/v1/leads/",
        json={"name": "T", "email": "t@example.com", "message": "buy", "source": "web", "phone": "123"},
    )
    body = r.json()
    assert body["category"] == "Hot" and body["confidence"] == 0.93 and body["fallback"] is False
    assert body["phone"] == "123"