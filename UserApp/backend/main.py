"""
UserApp/backend/main.py
=========================
FastAPI application entry point.

Start with:
    uvicorn UserApp.backend.main:app --reload --port 8000

Or from the project root:
    python -m uvicorn UserApp.backend.main:app --reload --port 8000
"""

import sys
import os

# Ensure project root is importable
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes.auth       import router as auth_router
from .routes.verify     import router as verify_router
from .routes.strategies import router as strategies_router
from .routes.signals    import router as signals_router

app = FastAPI(
    title       = "Intraday Analyzer — User API",
    description = "Multi-user strategy alert platform for NSE intraday trading.",
    version     = "1.0.0",
)

# ── CORS ─────────────────────────────────────────────────
# Allow the React dev server (5173) and production build
app.add_middleware(
    CORSMiddleware,
    allow_origins     = ["http://localhost:5173", "http://localhost:3000", "*"],
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)

# ── Routers ───────────────────────────────────────────────
app.include_router(auth_router)
app.include_router(verify_router)
app.include_router(strategies_router)
app.include_router(signals_router)


@app.get("/")
def root():
    return {
        "status"  : "running",
        "service" : "Intraday Analyzer User API",
        "docs"    : "/docs",
    }


@app.get("/health")
def health():
    return {"status": "ok"}
