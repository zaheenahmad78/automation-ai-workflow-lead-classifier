# AI Workflow Lead Classifier

> Project history: first built in 2024, rebuilt in 2026 with structured output, a human review queue and an evaluation set.

Classifies inbound sales leads into **Hot / Warm / Cold** using an LLM with **validated structured output**, generates a personalized reply, and routes **low-confidence leads to a human review queue**.

## Live Demo

| | Link |
|---|---|
| Frontend Dashboard | https://automation-ai-workflow-lead-classif.vercel.app |
| Backend API (Swagger) | https://automation-ai-workflow-lead-classifier.onrender.com/docs |
| Source code | https://github.com/zaheenahmad78/automation-ai-workflow-lead-classifier |

> The backend runs on a free Render instance, so the first request after a period of inactivity can take ~30–60 seconds.

## Features

- **Validated structured output**: Groq `openai/gpt-oss-20b` is called with `response_format={"type": "json_schema", "strict": true}` — strict schema forces the model to always return schema-valid JSON.
- **Pydantic validation**: the LLM output is parsed with `LLMClassification.model_validate_json()` instead of `json.loads()`. Invalid output triggers retries with error feedback (up to 3 attempts), then a safe low-confidence fallback.
- **Confidence score** (0–1) in every response.
- **Human-in-the-loop review**: leads with `confidence < 0.7` (or any fallback) are flagged `needs_review: true` / `review_status: "pending"`. Humans can `approve`, `edit` or `reject` them via dedicated endpoints.
- **API key protection**: `GET /api/v1/leads/` and all review endpoints require `x-api-key` (`ADMIN_API_KEY` in `.env`). `POST /api/v1/leads/` stays public for lead intake.
- **Evaluation harness**: run the classifier against **50 labelled leads** and get accuracy + per-class precision/recall/F1.
- **n8n integration**: n8n webhook posts leads to `POST /api/v1/leads/` and can poll `GET /api/v1/leads/pending-review`.
- **Next.js dashboard**: shows classified leads with category, reply, confidence, and review status.

## Tech Stack

FastAPI, Pydantic v2, Groq (`openai/gpt-oss-20b`, OpenAI-compatible API), Next.js, n8n, pytest, Render, Vercel.

## API Endpoints

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/leads/` | public | Submit a new lead |
| GET | `/api/v1/leads/` | `x-api-key` | List all leads |
| GET | `/api/v1/leads/pending-review` | `x-api-key` | List leads awaiting human review |
| POST | `/api/v1/leads/{id}/review` | `x-api-key` | `{"action": "approve"\|"edit"\|"reject"}` |

### Review decisions

- `{"action": "approve"}` → marks the LLM classification as correct.
- `{"action": "edit", "category": "Hot", "reply": "...", "confidence": 0.9}` → overrides the classification and reply.
- `{"action": "reject"}` → marks the lead as rejected.

All three clear `needs_review` and update `review_status`.

## Example Usage

```bash
curl -X POST https://automation-ai-workflow-lead-classifier.onrender.com/api/v1/leads/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Ambiguous",
    "email": "amb@test.com",
    "message": "not sure yet, maybe next quarter, depends on pricing",
    "source": "website"
  }'
```

Sample response (low confidence → routed to human review):

```json
{
  "id": 10,
  "category": "Warm",
  "reply": "Thanks for reaching out, Ambiguous. We understand pricing is a key factor...",
  "confidence": 0.6,
  "fallback": false,
  "needs_review": true,
  "review_status": "pending",
  "thread_id": "2a20b6cf-31f6-4bb5-8a79-25dd8960eb45"
}
```

Approve it:

```bash
curl -X POST https://automation-ai-workflow-lead-classifier.onrender.com/api/v1/leads/10/review \
  -H "x-api-key: <your ADMIN_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{"action": "approve"}'
```

## Evaluation

Evaluated on **50 labelled leads** (17 Hot, 17 Warm, 16 Cold) using `openai/gpt-oss-20b`:

| Metric | Value |
|---|---|
| Overall accuracy | **92.00%** (46/50) |
| Auto-approved accuracy (confidence >= 0.7) | **91.11%** (41/45) |
| Fallback rate | 0% (0/50) |

Per-class F1:

| Class | Precision | Recall | F1 |
|---|---|---|---|
| Hot | 1.00 | 0.76 | 0.87 |
| Warm | 0.81 | 1.00 | 0.89 |
| Cold | 1.00 | 1.00 | 1.00 |

All 4 errors were `Hot → Warm` misclassifications on borderline messages.

Reproduce:

```bash
cd backend
python -m eval.run_eval
```

The script sleeps 7 seconds between calls to stay within Groq's free-tier 10 RPM limit, so a full run takes ~6 minutes.

## Run Locally

1. Copy `.env.example` to `.env` and set:
   ```env
   GROQ_API_KEY=<your Groq API key>
   ADMIN_API_KEY=<choose a long random key>
   ```

2. Install and start the backend:
   ```bash
   cd backend
   pip install -r requirements.txt
   python -m uvicorn app.main:app --reload
   ```
   Swagger UI at http://127.0.0.1:8000/docs.

3. Start the frontend in a second terminal:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open http://localhost:3000.

4. (Optional) Import the n8n workflow from `n8n-workflow.json.json` and point its HTTP Request node to `http://127.0.0.1:8000/api/v1/leads/`.

## Deployment

| Part | Platform | Notes |
|---|---|---|
| Backend | Render (Python web service) | Set `GROQ_API_KEY` and `ADMIN_API_KEY` env vars |
| Frontend | Vercel (root directory `frontend`) | Set `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_ADMIN_API_KEY` |
| Storage | `leads.json` on disk | Fine for a demo; swap for Postgres in production |

## Tests

```bash
cd backend
pytest test_structured_output.py -v
```

**18 tests pass.** Tests mock the LLM, so no Groq API key is needed to run them. Coverage includes:

- strict JSON schema requirements (`additionalProperties: false`, required fields)
- `LLMClassification` validation (bad enum, empty reply, out-of-range confidence, extra fields)
- retry loop with error feedback and fallback after 3 failed attempts
- end-to-end `/api/v1/leads/` behaviour with a mocked LLM

## Roadmap

- Persistent review queue in Postgres instead of `leads.json`
- LangGraph `interrupt()` for the human review step
- Few-shot examples per class to push Hot recall above 0.76
- Multi-label classification (e.g. "Hot + Enterprise")
