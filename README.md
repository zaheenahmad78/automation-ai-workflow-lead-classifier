# Lead Automation System for Company X

Classifies inbound sales leads into **Hot / Warm / Cold** using an LLM with **validated structured output**, generates a personalized reply, and routes **low-confidence leads to a human review queue**.

## Live Demo
- Swagger: https://automation-ai-workflow-lead-classifier.onrender.com/docs
- Repo: https://github.com/zaheenahmad78/automation-ai-workflow-lead-classifier

## Features
- Structured output: Groq `openai/gpt-oss-20b` with strict JSON schema + Pydantic validation + retry + fallback
- Confidence score (0–1)
- Human-in-the-loop review: `confidence < 0.7` → `needs_review: true`, `review_status: "pending"`; approve / edit / reject endpoints
- API key protection: `GET /api/v1/leads/` and review endpoints need `x-api-key`; `POST` stays public
- Evaluation on 50 labelled leads
- n8n + Next.js dashboard

## Evaluation
| Metric | Value |
|---|---|
| Overall accuracy | **92.00%** (46/50) |
| Auto-approved (confidence >= 0.7) | **91.11%** (41/45) |
| Fallback rate | 0% |

Per-class F1: Hot 0.87, Warm 0.89, Cold 1.00

Reproduce: `cd backend && python -m eval.run_eval`

## API Endpoints
| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/leads/` | public | Submit lead |
| GET | `/api/v1/leads/` | `x-api-key` | List leads |
| GET | `/api/v1/leads/pending-review` | `x-api-key` | Pending reviews |
| POST | `/api/v1/leads/{id}/review` | `x-api-key` | approve / edit / reject |

## Run locally
1. Copy `.env.example` → `.env`, set `GROQ_API_KEY` and `ADMIN_API_KEY=dev-secret`
2. `cd backend && pip install -r requirements.txt && python -m uvicorn app.main:app --reload`
3. `cd frontend && npm install && npm run dev`

## Tests
`cd backend && pytest test_structured_output.py -v` — 18 tests pass.