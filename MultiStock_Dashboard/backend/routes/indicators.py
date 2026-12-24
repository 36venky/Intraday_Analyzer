from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List
from services.indicator_service import IndicatorService

router = APIRouter()
indicator_service = IndicatorService()

class IndicatorRequest(BaseModel):
    ticker: str
    interval: str
    period: str
    indicators: List[str]  # e.g., ['ema9', 'ema21', 'rsi', 'vwap']

@router.post("/indicators")
async def get_indicators(request: IndicatorRequest):
    """
    Calculate and return requested indicators for a stock.
    Reuses existing Dictionary/Indicators and Dictionary/Structure modules.
    """
    try:
        result = indicator_service.calculate_indicators(
            request.ticker,
            request.interval,
            request.period,
            request.indicators
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
