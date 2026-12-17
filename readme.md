# 🌿 CalmMind AI – Agentic Mental Wellness Companion

[![CI Tests](https://github.com/sindhujareddypendyala/ClamMind_AI_Agent/actions/workflows/test.yml/badge.svg)](https://github.com/sindhujareddypendyala/ClamMind_AI_Agent/actions/workflows/test.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3+-61DAFB.svg?logo=react)](https://react.dev)
[![Groq](https://img.shields.io/badge/Groq-Llama_3.1-F55036.svg)](https://groq.com)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0+-D71F00.svg)](https://www.sqlalchemy.org)

**CalmMind AI** is a full-stack, multi-agent mental wellness companion built with a React + Tailwind CSS + Framer Motion frontend (hosted on Vercel) and a FastAPI + SQLAlchemy + Alembic backend (hosted on Render with Neon PostgreSQL).

---

## ✨ Features

- **Secure Authentication & Temporary Demo Accounts:**
  - Email + password Sign Up (`name`, `age`, `occupation`, `email`, `password` with consent notice) and Log In using `bcrypt` hashing (enforcing minimum complexity and bcrypt's 72-byte limit).
  - Short-lived JWT access tokens kept strictly in JS memory + `httpOnly` `SameSite=Lax` refresh cookies proxied same-origin via `vercel.json`.
  - Refresh token storage via SHA-256 hashes with automatic token rotation and compromised-chain family revocation on reuse.
  - **"Try Demo"** button creating an isolated temporary user account (`is_guest=True`, auto-purged after 24 hours) with full user-level data scoping.
- **Persistent Multi-Device History:**
  - PostgreSQL (Neon) persistence via SQLAlchemy (`pool_pre_ping=True`) and Alembic migrations across `users`, `chat_sessions`, `messages`, `moods`, `plans`, `favorites`, `conversation_states`, and `refresh_tokens`.
  - Sidebar history grouped by **Today / Yesterday / Earlier** with pagination, auto-titling (~40 chars from the first user message), pinning, renaming, deleting, and cross-browser session restoration.
- **3-Way Context-Aware Domain Guard & Crisis Safety:**
  - Classifies every message as `wellbeing`, `crisis`, or `off_topic` before other agents run, using fast keyword pre-checks first and a delimited strict-JSON LLM classifier with the last 2 session turns for ambiguous follow-ups.
  - Crisis phrases across English, Hindi (Devanagari & Hinglish), and Telugu (native script & romanized) immediately return verified helplines (**Tele-MANAS 14416**, **Emergency 112**) and trigger a visible crisis banner in the UI.
  - Off-topic and crisis turns are excluded from Mood Tracker emotion statistics.
- **Async Multi-Agent Pipeline & Multi-Turn Groq Synthesis:**
  - Runs Emotion Detection, Context Memory, and Mood Trend Summary concurrently via `asyncio.gather` using a shared `PipelineState`.
  - Sends real multi-turn `[system, ...last 8-10 DB turns..., user message]` arrays to Groq Llama 3.1, retries once on `429`/timeout, logs metadata only (`user_id`, `latency_ms`, `status`, `error_type`), and never pollutes DB history when the LLM fails.
- **Interactive Wellness Tools & Markdown Formatting:**
  - Sanitized `react-markdown` + `remark-gfm` rendering for companion responses.
  - Actionable recommendation buttons directly launching guided Box Breathing, PMR, Body Scan & Grounding, Gratitude Reflection, or matching Wellness Plans.
  - Full Mood Tracker (daily/weekly/monthly charts), Mood Prediction, AI Wellness Planner, Favorites, Voice Input/TTS, Edit Profile, Export Data, and cascading account deletion (`DELETE /api/auth/my-data`).

---

## 🚨 Critical Crisis & Medical Safety

> [!IMPORTANT]
> **CalmMind AI is NOT a clinical healthcare provider, medical device, or crisis hotline.**
> The AI therapist agent is instructed never to diagnose, prescribe medication, or give clinical instructions.

### Verified Emergency Helplines
| Region | Helpline | Contact Number / Link | Availability |
| :--- | :--- | :--- | :--- |
| **India (Tele-MANAS)** | National Mental Health Hotline | **14416** or **1800-891-4416** | 24/7, Toll-Free, Multi-lingual |
| **India (Emergency)** | National Emergency Services | **112** | 24/7, Toll-Free |
| **India (KIRAN)** | Social Justice Helpline | **1800-599-0019** | 24/7, Toll-Free |
| **India (Vandrevala Foundation)** | Mental Health Crisis | **+91 9999 666 555** | 24/7 WhatsApp & Calling |
| **International** | Global Helpline Directory | [findahelpline.com](https://findahelpline.com) | Free, confidential worldwide |

---

## 🧠 Multi-Agent Architecture

```text
Authenticated User Message (POST /api/chat/message)
     │
     ▼
[Step 1] Domain Guard (Keywords + Last 2 Turns Context + Strict JSON LLM Classifier)
     ├── crisis ─────► Safe Crisis Intervention (Tele-MANAS 14416 / 112 + UI Banner, No Mood Logging)
     ├── off_topic ──► Friendly Redirect ("I'm here for emotional wellbeing...", No Exercises, No Mood Logging)
     │
     ▼ [wellbeing]
[Step 2] Async Parallel Gather (asyncio.gather + shared PipelineState)
     ├── Emotion Detection Agent
     ├── Memory Manager (Profile + DB turns + Active Plans + Favorites)
     └── Mood History Context
     │
     ▼
[Step 3] Parallel Support Agents
     ├── Recommendation Agent (Breathing, Grounding/PMR/Gratitude, Plan)
     └── Therapist Agent (CBT strategy & clinical boundaries)
     │
     ▼
[Step 4] Groq Llama 3.1 Multi-Turn Synthesis
     ├── Messages: [System Prompt + Mood Summary, ...Last 8-10 DB Turns..., New User Message]
     ├── Retry once on 429/Timeout (Metadata-only logging)
     ├── LLM Error ─► Return "I'm having trouble connecting, please try again." (NOT saved to DB history)
     └── Success ───► Save Assistant Message + Log Emotion/Mood + Update Conversation State
```

---

## 🛠️ Project Structure

```text
ClamMind_Agent_GenAI/
├── .github/workflows/test.yml   # GitHub Actions CI test workflow
├── alembic/                     # Versioned SQLAlchemy schema migrations
│   ├── env.py
│   └── versions/
├── agents/                      # Multi-agent modules
│   ├── crisis_detector.py       # Dual-layer crisis safety & metadata audit logging
│   ├── domain_guard.py          # 3-way classifier (wellbeing | crisis | off_topic)
│   ├── emotion_detector.py      # Emotion classifier
│   ├── knowledge_agent.py       # Wellness knowledge base retriever
│   ├── memory_manager.py        # User-scoped conversation & mood memory builder
│   ├── mood_prediction_agent.py # Longitudinal trend & coping forecasts
│   ├── recommendation_agent.py  # Exercise & plan selector
│   ├── state_tracker_agent.py   # Dialogue stage tracker
│   ├── therapist_agent.py       # CBT guidance generator
│   └── wellness_planner_agent.py
├── config/crisis_config.py      # Helplines & English/Hindi/Telugu crisis patterns
├── database/
│   ├── models.py                # SQLAlchemy ORM models (users, chat_sessions, messages, moods, plans, favorites, refresh_tokens)
│   ├── session.py               # Engine (pool_pre_ping=True) & SessionLocal
│   └── db_manager.py            # Scoped CRUD, token hashing & cascading deletion
├── prompts/templates.py         # Centralized system & classifier prompts
├── routers/
│   ├── auth.py                  # Register, login, demo, httpOnly refresh/logout, me, profile, export, delete
│   ├── chat.py                  # Paginated sessions, auto-titling, async chat route
│   ├── favorites.py             # User-scoped favorites
│   ├── mood.py                  # User-scoped mood logs & daily/weekly/monthly analytics
│   ├── plans.py                 # User-scoped wellness plans
│   └── voice.py                 # Authenticated audio transcription & TTS
├── services/
│   ├── agent_pipeline.py        # Async orchestrator with shared PipelineState
│   ├── gemini_service.py        # Multi-turn Groq client with retry & metadata logging
│   └── voice_service.py
├── utils/
│   ├── auth.py                  # Strict JWT Bearer dependencies (require_user, get_current_user_id)
│   ├── limiter.py               # Proxy-aware SlowAPI rate limiter (X-Forwarded-For & per-user)
│   ├── logging_config.py        # Metadata-only JSON logger
│   └── security.py              # Bcrypt (<=72 bytes), SHA-256 token hashing, JWT & startup validation
├── frontend/
│   ├── src/
│   │   ├── components/          # AuthScreen, ChatArea, Sidebar, MoodTracker, Planner, Exercises, Prediction, Favorites, Settings, ExportData
│   │   ├── context/AuthContext.jsx
│   │   ├── services/api.js      # In-memory Bearer token + cookie refresh + Reconnecting status
│   │   └── App.jsx
│   ├── vercel.json              # Same-origin /api/* reverse proxy to Render
│   └── vite.config.js
├── tests/                       # 75 Pytest tests (auth, scoping, golden Domain Guard, pipeline, resilience)
├── alembic.ini
├── main.py                      # FastAPI entry point
├── Procfile                     # Uvicorn start command with --proxy-headers
├── requirements.txt
└── .env.example
```

---

## 🚀 Quickstart & Local Setup

### 1. Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- Groq Cloud API Key ([console.groq.com](https://console.groq.com))

### 2. Backend Setup
```bash
git clone https://github.com/sindhujareddypendyala/ClamMind_AI_Agent.git
cd ClamMind_AI_Agent

python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Edit .env with your GROQ_API_KEY

# Run Alembic migrations (creates local SQLite DB if DATABASE_URL is unset)
alembic upgrade head

# Start FastAPI server
uvicorn main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
# Runs at http://localhost:3000 (proxying /api/* to localhost:8000)
```

---

## 🌐 Neon PostgreSQL & Render Deployment

1. **Run Alembic Migrations against Neon's Direct (Non-Pooled) URL:**
   ```bash
   DATABASE_URL="postgresql://<user>:<password>@<ep-endpoint>.<region>.aws.neon.tech/<dbname>?sslmode=require" alembic upgrade head
   ```
2. **Set Render Environment Variables:**
   Use Neon's **pooled** URL (`-pooler`) for `DATABASE_URL` in Render runtime, along with:
   - `GROQ_API_KEY`
   - `JWT_SECRET` (random >= 32-char secret; server fails fast if missing/weak when `ENVIRONMENT=production`)
   - `ENVIRONMENT=production`
   - `ALLOWED_ORIGINS=https://clammind-ai-agent.vercel.app`
3. **Render Start Command (`Procfile`):**
   ```bash
   uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips="*"
   ```

---

## 📋 Environment Variables Reference (`.env.example`)

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | **Yes** | — | Groq Cloud API key for Llama 3.1 inference |
| `GROQ_MODEL` | No | `openai/gpt-oss-20b` | Groq model identifier (with automatic fallback) |
| `DATABASE_URL` | Prod: **Yes** | Local SQLite | PostgreSQL connection URL (Neon) or SQLite URL |
| `JWT_SECRET` | Prod: **Yes** | Random ephemeral in dev | Cryptographic secret (`>= 32` chars); required in production |
| `JWT_ALGORITHM` | No | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `15` | JWT access token TTL in minutes |
| `REFRESH_TOKEN_EXPIRE_DAYS` | No | `7` | Refresh cookie TTL in days |
| `ENVIRONMENT` | No | `development` | `development` or `production` |
| `ALLOWED_ORIGINS` | No | `https://clammind-ai-agent.vercel.app` | Comma-separated CORS allowlist |

---

## 🧪 Running the Test Suite

All tests run with `pytest` using mocked Groq HTTP responses:

```bash
pytest -v
```

---

## 🛠️ Troubleshooting

### Neon `channel_binding=require` SSL Errors
Some older `libpq` / OpenSSL builds fail TLS handshakes when Neon connection strings include `channel_binding=require`. At startup (and during Alembic migrations), CalmMind AI automatically detects SSL/channel-binding connection failures, strips `channel_binding`, and retries while keeping `sslmode=require`. If you still encounter SSL issues on a host, remove `&channel_binding=require` from your `DATABASE_URL` while keeping `?sslmode=require`.

### Production Startup Failure (`DATABASE_URL` / `JWT_SECRET`)
When `ENVIRONMENT=production`, the FastAPI app fails fast at startup if `DATABASE_URL` is unset or `JWT_SECRET` is missing/under 32 characters.
