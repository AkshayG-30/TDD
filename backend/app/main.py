

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.api.routes import router

# Initialize logging
setup_logging()

# Create app
app = FastAPI(
    title="Temporal Knowledge Drift Detector",
    description=(
        "Detects when factual knowledge in LLM-generated answers may be outdated. "
        "Inspired by research on dynamically verifying time-sensitive factual knowledge in LLMs."
    ),
    version="0.1.0-mvp",
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ],
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(router)


@app.get("/")
async def root():
    return {
        "name": "Temporal Knowledge Drift Detector",
        "version": "0.1.0-mvp",
        "docs": "/docs",
        "api": "/api/analyze",
    }
