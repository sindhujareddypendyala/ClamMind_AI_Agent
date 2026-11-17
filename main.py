import os
import sys
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from utils.limiter import limiter

# Ensure repository root is in Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database.db_manager import init_db
from routers import auth, chat, mood, plans, favorites, voice

app = FastAPI(
    title="CalmMind AI API",
    description="Multi-agent mental wellness companion API",
    version="1.0.0"
)

# Attach SlowAPI rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS configuration
default_origins = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "https://clammind-ai-agent.vercel.app",
]
env_origins = os.getenv("ALLOWED_ORIGINS", "")
allowed_origins = [orig.strip() for orig in env_origins.split(",") if orig.strip()] if env_origins else default_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database schema
init_db()

# Register API Routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication & Settings"])
app.include_router(chat.router, prefix="/api/chat", tags=["AI Chat Companion"])
app.include_router(mood.router, prefix="/api/mood", tags=["Mood Tracker"])
app.include_router(plans.router, prefix="/api/plans", tags=["Wellness Planner"])
app.include_router(favorites.router, prefix="/api/favorites", tags=["Favorites"])
app.include_router(voice.router, prefix="/api/voice", tags=["Voice Input & TTS"])

@app.get("/")
def read_root():
    return {"message": "CalmMind AI API is active. Exposing endpoints for React application."}
