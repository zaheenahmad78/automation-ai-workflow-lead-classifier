# Lead Automation System

A production-ready lead management system that classifies inbound leads using LLM (Groq) and displays them on a dashboard.

## 🏗️ Architecture

```mermaid
flowchart LR
    A[Webhook/n8n] --> B[FastAPI Backend]
    B --> C[Groq LLM]
    C --> D[(leads.json)]
    D --> E[Next.js Frontend]
