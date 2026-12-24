from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict
from database import get_dashboard_state, save_dashboard_state, clear_dashboard_state

router = APIRouter()

class DashboardState(BaseModel):
    tickers: List[str]
    interval: str
    period: str
    refreshRate: int
    indicators: Dict[str, bool]
    sidebarOpen: bool

@router.get("/state")
async def get_state():
    """Get the current dashboard state from SQLite"""
    state = get_dashboard_state()
    if state is None:
        raise HTTPException(status_code=404, detail="State not found")
    return state

@router.post("/state")
async def update_state(state: DashboardState):
    """Save the dashboard state to SQLite"""
    success = save_dashboard_state(state.dict())
    if not success:
        raise HTTPException(status_code=500, detail="Failed to save state")
    return {"status": "success"}

@router.delete("/state/clear")
async def clear_state():
    """Clear all tickers from the dashboard"""
    success = clear_dashboard_state()
    if not success:
        raise HTTPException(status_code=500, detail="Failed to clear state")
    return {"status": "success"}
