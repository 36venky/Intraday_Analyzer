from fastapi import APIRouter
from datetime import datetime, time
import pytz

router = APIRouter()

@router.get("/status")
async def get_market_status():
    """
    Check if NSE market is currently open.
    Market hours: 09:15 - 15:30 IST, Monday-Friday
    """
    ist = pytz.timezone("Asia/Kolkata")
    now = datetime.now(ist)
    
    # Check if weekend
    if now.weekday() >= 5:  # Saturday=5, Sunday=6
        return {
            "is_open": False,
            "reason": "Weekend",
            "current_time": now.strftime("%Y-%m-%d %H:%M:%S %Z")
        }
    
    # Check if within market hours
    market_open = time(9, 15)
    market_close = time(15, 30)
    current_time = now.time()
    
    is_open = market_open <= current_time <= market_close
    
    return {
        "is_open": is_open,
        "current_time": now.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "market_open": "09:15 IST",
        "market_close": "15:30 IST",
        "day_of_week": now.strftime("%A")
    }
