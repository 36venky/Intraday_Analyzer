"""
UserApp/backend/routes/strategies.py
=======================================
POST   /api/strategies/parse          — parse plain-English strategy (preview, no save)
POST   /api/strategies                — save a strategy
GET    /api/strategies                — list user's strategies
GET    /api/strategies/{id}           — get single strategy
PATCH  /api/strategies/{id}/toggle    — enable / disable
DELETE /api/strategies/{id}           — delete

All endpoints are scoped to the authenticated user — they cannot
read or modify other users' strategies.
"""

import sys
import os

# Ensure project root is on path so StrategyEngine imports work
_PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel
from typing import Optional

from ..core.deps import get_current_user
from ..db.strategies import (
    save_strategy, list_strategies, get_strategy,
    toggle_strategy, delete_strategy,
)

# Import StrategyEngine from the existing codebase
from StrategyEngine.parser   import parse_strategy
from StrategyEngine.groups   import available_groups, GROUP_LABELS

router = APIRouter(prefix="/api/strategies", tags=["strategies"])


# ── Schemas ───────────────────────────────────────────────

class ParseIn(BaseModel):
    text : str
    name : Optional[str] = "Unnamed Strategy"


class SaveIn(BaseModel):
    name           : str
    raw_text       : str
    strategy_json  : dict
    stock_group    : str  = "ALL"
    alert_whatsapp : bool = True


class ToggleIn(BaseModel):
    active: bool


# ── Endpoints ────────────────────────────────────────────

@router.post("/parse")
def parse(body: ParseIn, current_user: dict = Depends(get_current_user)):
    """
    Parse a plain-English strategy and return the structured preview.
    Does NOT save anything — purely for the live preview in the UI.
    """
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="Strategy text cannot be empty.")

    result = parse_strategy(
        text          = body.text,
        name          = body.name or "Unnamed Strategy",
        auto_fallback = True,
    )
    return result


@router.post("", status_code=201)
def save(body: SaveIn, current_user: dict = Depends(get_current_user)):
    """Save a parsed strategy for the current user."""
    # Check at least one condition parsed
    conditions = body.strategy_json.get("conditions", [])
    has_valid  = any(c.get("status") in ("parsed", "llm_fixed") for c in conditions)
    if not has_valid:
        raise HTTPException(
            status_code=400,
            detail="Strategy has no valid parsed conditions. Fix before saving."
        )
    if not body.strategy_json.get("signal"):
        raise HTTPException(
            status_code=400,
            detail="Strategy must include a BUY or SELL signal."
        )

    sid = save_strategy(
        user_id        = current_user["id"],
        name           = body.name,
        raw_text       = body.raw_text,
        strategy_json  = body.strategy_json,
        stock_group    = body.stock_group,
        alert_whatsapp = body.alert_whatsapp,
    )
    return {"id": sid, "detail": "Strategy saved."}


@router.get("")
def list_all(current_user: dict = Depends(get_current_user)):
    """Return all strategies for the current user."""
    strategies = list_strategies(current_user["id"])
    # Strip strategy_json blob from list view — return compact rows
    result = []
    for s in strategies:
        sj = s.get("strategy_json", {})
        result.append({
            "id"             : s["id"],
            "name"           : s["name"],
            "raw_text"       : s["raw_text"],
            "stock_group"    : s["stock_group"],
            "active"         : bool(s["active"]),
            "alert_whatsapp" : bool(s["alert_whatsapp"]),
            "created_at"     : s["created_at"],
            "last_triggered" : s["last_triggered"],
            "signal"         : sj.get("signal"),
            "condition_count": len(sj.get("conditions", [])),
            "condition_logic": sj.get("condition_logic", "AND"),
        })
    return result


@router.get("/groups")
def groups(_: dict = Depends(get_current_user)):
    """Return available stock groups for the dropdown."""
    return [
        {"value": g, "label": GROUP_LABELS.get(g, g)}
        for g in available_groups()
    ]


@router.get("/{strategy_id}")
def get_one(strategy_id: int, current_user: dict = Depends(get_current_user)):
    """Return full strategy detail including conditions."""
    s = get_strategy(strategy_id, current_user["id"])
    if not s:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    return s


@router.patch("/{strategy_id}/toggle")
def toggle(strategy_id: int, body: ToggleIn, current_user: dict = Depends(get_current_user)):
    s = get_strategy(strategy_id, current_user["id"])
    if not s:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    toggle_strategy(strategy_id, current_user["id"], body.active)
    return {"detail": f"Strategy {'enabled' if body.active else 'paused'}."}


@router.delete("/{strategy_id}", status_code=204)
def delete(strategy_id: int, current_user: dict = Depends(get_current_user)):
    s = get_strategy(strategy_id, current_user["id"])
    if not s:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    delete_strategy(strategy_id, current_user["id"])
