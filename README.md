# Lead Automation System

A production-ready lead management system that classifies inbound leads using LLM (Groq) and displays them on a dashboard.

## 🚀 Live Demo
- **Frontend Dashboard:** [https://automation-ai-workflow-lead-classif.vercel.app](https://automation-ai-workflow-lead-classif.vercel.app)
- **Backend API Docs:** [https://automation-ai-workflow-lead-classifier.onrender.com/docs](https://automation-ai-workflow-lead-classifier.onrender.com/docs)

> **Note:** The backend is hosted on Render's free tier. It may take 30-50 seconds to wake up if inactive.

## 🏗️ Architecture

```mermaid
flowchart LR
    A[Webhook/n8n] --> B[FastAPI Backend]
    B --> C[Groq LLM]
    C --> D[(leads.json)]
    D --> E[Next.js Frontend]
