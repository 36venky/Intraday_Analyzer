"""
routes/preferences.py
=====================
API endpoints for managing user preferences (global indicator settings).
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from database import (
    save_global_indicators,
    get_global_indicators,
    update_recent_ticker,
    get_recent_tickers,
    delete_recent_ticker,
)

router = APIRouter()

class GlobalIndicators(BaseModel):
    indicators: dict

@router.post("/preferences/indicators")
async def save_indicators(prefs: GlobalIndicators):
    """Save global indicator preferences (applies to all stocks)."""
    success = save_global_indicators(prefs.indicators)
    
    if success:
        return {"status": "success", "message": "Global preferences saved"}
    else:
        raise HTTPException(status_code=500, detail="Failed to save preferences")

@router.get("/preferences/indicators")
async def get_indicators():
    """Get global indicator preferences."""
    prefs = get_global_indicators()
    
    if prefs:
        return {"indicators": prefs}
    else:
        return {"indicators": None}

@router.post("/preferences/recent/{ticker}")
async def add_recent_ticker(ticker: str):
    """Add or update a ticker in recent list."""
    update_recent_ticker(ticker)
    return {"status": "success", "ticker": ticker}

@router.get("/preferences/recent")
async def list_recent_tickers(limit: int = 20):
    """Get recent tickers."""
    tickers = get_recent_tickers(limit)
    return {"tickers": tickers}

@router.delete("/preferences/recent/{ticker}")
async def remove_recent_ticker(ticker: str):
    """Remove a ticker from recent list."""
    delete_recent_ticker(ticker)
    return {"status": "success", "ticker": ticker}
