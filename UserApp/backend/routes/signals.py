"""
UserApp/backend/routes/signals.py
====================================
GET /api/signals          — paginated list of fired signals for the user
GET /api/signals/count    — total count (for badge)
"""

from fastapi import APIRouter, Depends, Query

from ..core.deps import get_current_user
from ..db.signals import get_signals, count_signals

router = APIRouter(prefix="/api/signals", tags=["signals"])


@router.get("")
def list_signals(
    limit  : int = Query(default=50, ge=1, le=200),
    offset : int = Query(default=0,  ge=0),
    current_user: dict = Depends(get_current_user),
):
    signals = get_signals(current_user["id"], limit=limit, offset=offset)
    return {
        "total"   : count_signals(current_user["id"]),
        "signals" : signals,
    }


@router.get("/count")
def signal_count(current_user: dict = Depends(get_current_user)):
    return {"count": count_signals(current_user["id"])}
