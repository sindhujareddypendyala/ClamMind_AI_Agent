# 🌿 CalmMind AI – Agentic Mental Wellness Companion

[![CI Tests](https://github.com/sindhujareddypendyala/ClamMind_AI_Agent/actions/workflows/test.yml/badge.svg)](https://github.com/sindhujareddypendyala/ClamMind_AI_Agent/actions/workflows/test.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.0+-61DAFB.svg?logo=react)](https://react.dev)
[![Groq](https://img.shields.io/badge/Groq-Llama_3.1-F55036.svg)](https://groq.com)

**CalmMind AI** is a production-ready, agentic mental wellness companion built with a React + Tailwind CSS frontend and a resilient FastAPI backend. It features a multi-agent therapeutic reasoning pipeline, dual-layer crisis safety intervention, anonymous per-user session isolation, and personalized CBT-grounded wellness support.

---

## 🚨 Critical Crisis & Medical Safety

> [!IMPORTANT]
> **CalmMind AI is NOT a clinical healthcare provider, medical device, or suicide prevention hotline.**
> The AI therapist agent is constrained to never diagnose, prescribe medication, or give clinical instructions. If you or someone you know is in distress, immediate professional help is available 24/7.

### Verified Emergency Helplines
| Region | Helpline | Contact Number / Link | Availability |
| :--- | :--- | :--- | :--- |
| **India (Tele-MANAS)** | National Mental Health Hotline | **14416** or **1800-891-4416** | 24/7, Toll-Free, Multi-lingual |
| **India (Emergency)** | National Emergency Services | **112** | 24/7, Toll-Free |
| **India (Kiran)** | Social Justice Helpline | **1800-599-0019** | 24/7, Toll-Free |
| **India (Vandrevala Foundation)** | Mental Health Crisis | **+91 9999 666 555** | 24/7 WhatsApp & Calling |
| **International** | Global Helpline Directory | [findahelpline.com](https://findahelpline.com) | Free, confidential worldwide |

---

## 🧠 Multi-Agent Architecture

Every user interaction traverses a sequential, resilient multi-agent pipeline:

```text
User Message
     │
     ▼
[Step 0] Crisis Intervention Agent (Dual-layer deterministic regex + LLM risk classifier)
     ├── Elevated/Acute Risk ──► Direct Crisis Intervention (Verified Helplines, Bypasses Domain Guard)
     │
     ▼ [Standard Wellness Flow]
[Step 1] Domain Guard Agent (Blocks non-wellness topics with prompt injection protection)
     │
     ▼
[Step 2] Emotion Detection Agent (Classifies dominant emotional state)
     │
     ▼
[Step 3] Context Memory Agent (Retrieves short & long-term conversation history)
     │
     ▼
[Step 4] Therapist Agent (CBT active listening and grounding guidance)
     │
     ▼
[Step 5] Mood History Agent (User-scoped longitudinal wellness scoring)
     │
     ▼
[Step 6] Recommendation Agent (Contextual breathing, grounding, and habits)
     │
     ▼
[Step 7] Response Synthesis Agent (Synthesizes warm, non-judgmental response)
     │
     ▼
Assistant Response + Automatic Mood Score Logging
```

---

## 🔒 Privacy, Security & Access Modes

- **Guest Mode (Zero Signup Barrier):** Anyone can immediately open the app and chat with the AI companion. Guests are allocated an in-memory session (`GuestSessionStore` with 2-hour TTL eviction). Guest chats, mood entries, and conversation turns are **never written to SQLite**, guaranteeing complete privacy and zero database pollution.
- **Full JWT Authentication & Authorization:** Registered users authenticate with email & password (hashed using bcrypt with minimum complexity enforcement). Users receive short-lived JWT access tokens (15 minutes) and httpOnly Secure refresh tokens (7 days) with token rotation on refresh.
- **Guest Conversation Import:** Upon creating an account, users are prompted with an optional one-click action to import their recent in-memory guest conversation into their permanent account.
- **Strict Route Protection:** Protected features (Wellness Planner, Mood Tracker, Wellness Exercises, Mood Prediction, Favorites, Export Data, Edit Profile) require authenticated status (`require_user`). Guests attempting to access protected endpoints receive 401 Unauthorized, while the frontend displays friendly unlock modals without hard redirects.
- **BOLA / IDOR Defense:** All database queries are strictly scoped to the authenticated `user_id`. Callers can never inspect, modify, or delete another user's conversations, mood logs, or favorites.
- **Data Rights & Purge Endpoint:** Registered users retain absolute rights to export their data or trigger a cascading permanent purge (`DELETE /api/auth/my-data`).
- **Prompt Injection Defense:** User text is strictly isolated inside `<user_input>` XML tags with explicit negative instructions preventing model role-overrides.
- **Rate Limiting:** SlowAPI rate limiters (`30 req/min` on chat, `10 req/min` on login, `5 req/min` on password reset) protect against brute-force attacks and abuse.
- **CORS Allowlist:** Dynamic origin verification via `ALLOWED_ORIGINS` environment variable.

---

## 🛠️ Project Structure & Entry Points

> [!NOTE]
> The canonical backend entry point is `main.py` at the repository root. Legacy Streamlit files (`app.py`, `views/`) are retained strictly for backward evaluation.

```text
ClamMind_Agent_GenAI/
├── .github/
│   └── workflows/
│       └── test.yml          # GitHub Actions CI workflow
├── agents/                   # Core pipeline agents
│   ├── crisis_detector.py    # Dual-layer crisis safety agent
│   ├── domain_guard.py       # Topic guard and injection shield
│   ├── emotion_detector.py   # Emotion classification
│   ├── knowledge_agent.py    # Mental health knowledge base retriever
│   ├── memory_manager.py     # Conversation memory recall
│   ├── mood_prediction_agent.py # Longitudinal analytics
│   ├── recommendation_agent.py # Breathing & grounding exercises
│   ├── state_tracker_agent.py # Dialogue turn tracker
│   ├── therapist_agent.py    # Empathetic CBT guidance
│   └── wellness_planner_agent.py # Micro-goal plan generator
├── config/
│   └── crisis_config.py      # Verified hotlines and multi-lingual patterns
├── database/
│   └── db_manager.py         # SQLite manager with migrations, refresh tokens & cascade deletes
├── knowledge_base/
│   └── mental_health.json    # Structured wellness knowledge base
├── prompts/
│   └── templates.py          # Centralized prompts with clinical boundaries
├── routers/                  # Scoped FastAPI API endpoints
│   ├── auth.py               # JWT auth, signup, login, refresh, profile, export & purge
│   ├── chat.py               # Conversations & messages (guest in-memory & user DB)
│   ├── favorites.py          # Bookmarked responses & exercises
│   ├── mood.py               # Check-in logs & chronological trend charts
│   ├── plans.py              # Personalized wellness plans
│   └── voice.py              # Audio transcription & TTS with size validation
├── services/
│   ├── agent_pipeline.py     # Resilient multi-agent orchestrator (guest & user modes)
│   ├── gemini_service.py     # Groq Llama 3.1 client with backoff retry
│   ├── guest_session_manager.py # In-memory TTL guest session store
│   └── voice_service.py      # Speech-to-text with concurrency UUID isolation
├── tests/                    # Comprehensive Pytest test suite (32 tests)
│   ├── test_auth_guest.py    # Guest mode, JWT auth, BOLA isolation, token rotation
│   ├── test_crisis_detection.py # Acute/elevated crisis & hotline verification
│   ├── test_pipeline_flow.py # Memory recall, mood aggregation & plan generation
│   ├── test_privacy_security.py # Session isolation & data rights
│   └── test_validation_resilience.py # Input validation, injection & off-topic redirect
├── utils/
│   ├── auth.py               # Dependencies (get_current_user_optional, require_user)
│   ├── helpers.py            # Text cleaning utilities
│   ├── limiter.py            # SlowAPI rate limiter
│   └── security.py           # Bcrypt password hashing & JWT token handling
├── frontend/                 # React + Tailwind CSS client
│   ├── src/
│   │   ├── components/       # ChatArea, MoodTracker, Planner, Settings, AuthModal, ProtectedRoute
│   │   ├── context/          # AuthContext (login, signup, guest session, token refresh)
│   │   ├── services/api.js   # Axios client with bearer token & guest session interceptors
│   │   └── App.jsx           # Application wrapper & protected route dispatching
│   ├── vercel.json           # Vercel proxy rewrite configuration
│   └── vite.config.js        # Vite dev server proxy
├── main.py                   # FastAPI production server
├── requirements.txt          # Python dependencies
└── .env.example              # Environment variables template
```

---

## 🚀 Quickstart & Local Setup

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ and npm
- A free Groq Cloud API Key ([console.groq.com](https://console.groq.com))

### 2. Backend Setup
```bash
# Clone the repository
git clone https://github.com/sindhujareddypendyala/ClamMind_AI_Agent.git
cd ClamMind_AI_Agent

# Create and activate virtual environment
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
copy .env.example .env
# Edit .env and supply your GROQ_API_KEY

# Run FastAPI backend
uvicorn main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd frontend

# Install Node dependencies
npm install

# Start Vite development server
npm run dev
# Frontend runs at http://localhost:3000
```

---

## 🧪 Running the Test Suite

The test suite runs with `pytest` and mocks external Groq API calls to ensure lightning-fast, zero-cost execution in CI and local environments:

```bash
# Run all 32 unit & integration tests
pytest -v

# Run a specific test suite
pytest tests/test_auth_guest.py -v
pytest tests/test_crisis_detection.py -v
pytest tests/test_privacy_security.py -v
pytest tests/test_validation_resilience.py -v
pytest tests/test_pipeline_flow.py -v
```

---

## 🌐 Deployment Architecture & Persistent Storage

- **Frontend Host:** Deployed on **Vercel** (`https://clammind-ai-agent.vercel.app`), proxying `/api/*` to the backend.
- **Backend Host:** Deployed on **Render** (`https://clammind-ai-agent.onrender.com`).

> [!WARNING]
> **Ephemeral Filesystem Notice (Render Free Tier):**
> On free Render instances, local container storage is ephemeral. Container restarts or inactivity spin-downs will recreate a blank SQLite file. For persistent production storage, consider either:
> 1. Attaching a **Render Persistent Disk** mounted at `/data` and setting `DATABASE_PATH=/data/calmmind.db`.
> 2. Switching `database/db_manager.py` to a managed cloud database such as **Supabase (PostgreSQL)**, **Neon**, or **Turso (libSQL)**.

---

## 📋 Environment Variables Reference

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | **Yes** | — | Groq Cloud API key for Llama 3.1 inference |
| `ALLOWED_ORIGINS` | No | `http://localhost:3000,http://localhost:5173,https://clammind-ai-agent.vercel.app` | Comma-separated list of allowed CORS origins |
| `DATABASE_PATH` | No | `calmmind.db` | Absolute or relative path to the SQLite database file |
| `JWT_SECRET` | No (Recommended in Prod) | `calmmind_production_grade_jwt_secret_key...` | Cryptographic secret for signing JWT access tokens |
| `JWT_ALGORITHM` | No | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `15` | Expiration time for JWT access tokens in minutes |
| `REFRESH_TOKEN_EXPIRE_DAYS` | No | `7` | Expiration time for refresh tokens in days |

---

## ⚠️ Known Limitations & Future Work

1. **Audio Transcription Language:** Google Web Speech API used by `speech_recognition` defaults to English. Transliterated Indian languages (Hinglish, Telugu) in voice audio require integration with a multi-lingual model like Whisper.
2. **Ephemeral Disk on Free-Tier:** As noted above, SQLite on serverless/ephemeral hosts resets on cold restarts unless connected to persistent storage.
3. **Medical Boundaries:** CalmMind AI is an emotional wellness companion and should never replace human clinical therapy.

---

## 👩‍💻 Author

**Sindhuja Reddy Pendyala**  
*B.Tech Data Science | Aspiring AI/ML Engineer*
