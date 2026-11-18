"""
Utils/SignalFormatter.py
=========================
Standard signal formatting across all strategies.

Every signal line starts with:
1. Current datetime (HH:MM:SS)
2. Candle timestamp (that triggered signal)
3. Ticker symbol
4. R² value
5. Volume ratio
6. Smooth value
... followed by strategy-specific data
"""

import logging
from datetime import datetime
from Dependencies.Utils.Fluctuation import is_fluctuation
from Dependencies.Utils.Smooth import smooth
from Dictionary.Indicators.Volume import volume_ratio


def get_standard_metrics(ticker: str) -> dict:
    """
    Get standard metrics for any ticker.
    
    Returns
    -------
    dict with keys:
        - r2: float (0-1)
        - vol_ratio: float
        - smooth_val: float
        - current_time: str (HH:MM:SS)
    """
    # Current time
    current_time = datetime.now().strftime("%H:%M:%S")
    
    # R² value
    try:
        r2 = is_fluctuation(ticker)
        if r2 is None or r2 == 0:
            r2 = 0.0
    except Exception as e:
        logging.warning(f"[SignalFormatter] R² calculation failed for {ticker}: {e}")
        r2 = 0.0
    
    # Volume ratio
    try:
        vol = volume_ratio(ticker)
        vol_ratio = vol[0] if vol is not None else 0.0
    except Exception as e:
        logging.warning(f"[SignalFormatter] Volume ratio failed for {ticker}: {e}")
        vol_ratio = 0.0
    
    # Smooth value
    try:
        sm = smooth(ticker)
        smooth_val = sm if sm is not None else 0.0
    except Exception as e:
        logging.warning(f"[SignalFormatter] Smooth calculation failed for {ticker}: {e}")
        smooth_val = 0.0
    
    return {
        "r2": round(r2, 2),
        "vol_ratio": round(vol_ratio, 2),
        "smooth_val": round(smooth_val, 4),
        "current_time": current_time
    }


def format_signal_line(
    ticker: str,
    candle_timestamp: str,
    strategy_data: str,
    include_metrics: bool = True
) -> str:
    """
    Format a complete signal line with standard prefix and ticker at the end.
    
    Parameters
    ----------
    ticker           : Ticker symbol (e.g., "OMNI.NS")
    candle_timestamp : Timestamp of the candle that triggered signal (e.g., "2024-01-15 10:30:00")
    strategy_data    : Strategy-specific data string
    include_metrics  : If True, includes r2, vol_ratio, smooth (default True)
    
    Returns
    -------
    Formatted signal line string with newline
    
    Example
    -------
    >>> format_signal_line(
    ...     "OMNI.NS",
    ...     "2024-01-15 10:30:00",
    ...     "level=250.40,entry=249.50,direction=short"
    ... )
    "10:30:15,2024-01-15 10:30:00,r2=0.85,vol=1.52,sm=0.0234,level=250.40,entry=249.50,direction=short,OMNI.NS\\n"
    """
    if include_metrics:
        metrics = get_standard_metrics(ticker)
        
        # Format: current_time,candle_time,r2=X,vol=Y,sm=Z,strategy_data,TICKER
        return (
            f"{metrics['current_time']},"
            f"{candle_timestamp},"
            f"r2={metrics['r2']},"
            f"vol={metrics['vol_ratio']},"
            f"sm={metrics['smooth_val']},"
            f"{strategy_data},"
            f"{ticker}\n"
        )
    else:
        # Without metrics: current_time,candle_time,strategy_data,TICKER
        current_time = datetime.now().strftime("%H:%M:%S")
        return f"{current_time},{candle_timestamp},{strategy_data},{ticker}\n"


def format_signal_meta(ticker: str, strategy_meta: dict) -> dict:
    """
    Format signal metadata with standard metrics for database storage.
    
    Parameters
    ----------
    ticker        : Ticker symbol
    strategy_meta : Dictionary with strategy-specific metadata
    
    Returns
    -------
    Complete metadata dict with standard metrics added
    """
    metrics = get_standard_metrics(ticker)
    
    # Merge standard metrics with strategy-specific metadata
    complete_meta = {
        "r2": metrics["r2"],
        "vol_ratio": metrics["vol_ratio"],
        "smooth_val": metrics["smooth_val"],
        **strategy_meta  # Strategy data comes after standard metrics
    }
    
    return complete_meta


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    
    from Data_Manager import Download
    
    # Test
    tickers = ["OMNI.NS"]
    Download(tickers, "7d")
    
    print("Testing signal formatter...\n")
    
    # Test standard metrics
    metrics = get_standard_metrics("OMNI.NS")
    print(f"Standard metrics for OMNI.NS:")
    print(f"  R²: {metrics['r2']}")
    print(f"  Vol Ratio: {metrics['vol_ratio']}")
    print(f"  Smooth: {metrics['smooth_val']}")
    print(f"  Time: {metrics['current_time']}")
    
    # Test signal line formatting
    print(f"\nFormatted signal line:")
    line = format_signal_line(
        "OMNI.NS",
        "2024-01-15 10:30:00",
        "level=250.40,entry=249.50,direction=short"
    )
    print(line)
    
    # Test metadata formatting
    print(f"\nFormatted metadata:")
    meta = format_signal_meta(
        "OMNI.NS",
        {
            "level_price": 250.40,
            "entry_price": 249.50,
            "direction": "short"
        }
    )
    print(meta)
