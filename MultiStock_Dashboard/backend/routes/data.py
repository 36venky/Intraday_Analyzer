from fastapi import APIRouter, HTTPException, Query
from services.data_service import DataService

router = APIRouter()
data_service = DataService()

@router.get("/data")
async def get_stock_data(
    ticker: str = Query(..., description="Stock ticker symbol (e.g., RELIANCE.NS)"),
    interval: str = Query("15m", description="Candle interval (1m, 5m, 15m, 1h, 1d)"),
    period: str = Query("1d", description="Time period (1d, 5d, 1mo, 3mo, 6mo, 1y)")
):
    """
    Fetch OHLCV data for a stock ticker.
    Reuses existing Data_Manager.data.fetch_clean_data logic.
    """
    try:
        result = data_service.fetch_stock_data(ticker, interval, period)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
