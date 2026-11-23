"""
Data_Manager/hw_confluence.py
==============================
Storage and computation of High-Weight Confluence levels.

HW Confluence = 2+ swing highs/lows with weight > 5% within 0.5% of each other.
These represent critical support/resistance zones validated by multiple strong moves.

Computed once at startup/data-refresh and stored in global dictionary for fast access.
"""

import os
import sys
import logging
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Data_Manager import get_data
from Dictionary.Structure.Highs_Lows import (
    get_confirmed_swings,
    get_high_weight_confluence
)

# =========================================================
# GLOBAL STORAGE
# =========================================================

HW_CONFLUENCE_DATA = {}

# =========================================================
# COMPUTATION
# =========================================================

def compute_hw_confluence_levels(
    ticker: str,
    intervals: list[str] = None
) -> dict:
    """
    Compute HW confluence levels for a ticker across specified intervals.
    
    Parameters
    ----------
    ticker    : Ticker symbol (e.g., "OMNI.NS")
    intervals : List of intervals to compute (default: ["1d", "4h", "1h"])
    
    Returns
    -------
    dict with structure:
        {
            "1d": {"highs": [250.40, 255.20], "lows": [235.57]},
            "4h": {"highs": [...], "lows": [...]},
            "1h": {"highs": [...], "lows": [...]},
            "last_updated": "2024-01-15 10:30:00"
        }
    """
    if intervals is None:
        intervals = ["1d", "4h", "1h"]
    
    result = {}
    
    for interval in intervals:
        try:
            df = get_data(ticker, interval)
            
            if df is None or df.empty:
                logging.warning(
                    f"[HW Confluence] {ticker} {interval} - no data available"
                )
                result[interval] = {"highs": [], "lows": []}
                continue
            
            # Get confirmed swings with weights
            swings = get_confirmed_swings(
                df,
                window=3,
                significance=0.005,
                confirm_pct=0.01
            )
            
            if not swings:
                logging.debug(f"[HW Confluence] {ticker} {interval} - no swings detected")
                result[interval] = {"highs": [], "lows": []}
                continue
            
            # Log swing details for debugging
            high_swings = [s for s in swings if s["type"] == "high"]
            low_swings = [s for s in swings if s["type"] == "low"]
            logging.debug(
                f"[HW Confluence] {ticker} {interval} - {len(high_swings)} high swings, "
                f"{len(low_swings)} low swings detected"
            )
            
            # Get HW confluence levels (weight > 3%, within 1%)
            hw_conf = get_high_weight_confluence(
                swings,
                min_weight=3.0,      # Lowered from 5.0
                tolerance=0.01       # Widened from 0.005
            )
            
            # Log how many meet weight threshold
            heavy_highs = [s for s in high_swings if s.get("weight", 0) > 3.0]
            heavy_lows = [s for s in low_swings if s.get("weight", 0) > 3.0]
            logging.debug(
                f"[HW Confluence] {ticker} {interval} - "
                f"{len(heavy_highs)} high swings with weight>3%, "
                f"{len(heavy_lows)} low swings with weight>3%"
            )
            
            result[interval] = {
                "highs": hw_conf.get("highs", []),
                "lows": hw_conf.get("lows", [])
            }
            
            logging.info(
                f"[HW Confluence] {ticker} {interval} - "
                f"{len(hw_conf['highs'])} HW highs, {len(hw_conf['lows'])} HW lows FINAL"
            )
            
        except Exception as e:
            logging.error(
                f"[HW Confluence] {ticker} {interval} error: {e}",
                exc_info=True
            )
            result[interval] = {"highs": [], "lows": []}
    
    result["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return result


# =========================================================
# STORAGE
# =========================================================

def store_hw_confluence(ticker: str, levels_dict: dict) -> None:
    """
    Store HW confluence levels for a ticker in the global dictionary.
    
    Parameters
    ----------
    ticker      : Ticker symbol
    levels_dict : Output from compute_hw_confluence_levels()
    """
    HW_CONFLUENCE_DATA[ticker] = levels_dict
    logging.debug(f"[HW Confluence] Stored levels for {ticker}")


def get_hw_confluence(ticker: str, interval: str = None) -> dict:
    """
    Retrieve stored HW confluence levels for a ticker.
    
    Parameters
    ----------
    ticker   : Ticker symbol
    interval : Optional - specific interval to retrieve
               If None, returns all intervals
    
    Returns
    -------
    dict with highs/lows lists, or empty dict if not found
    """
    if ticker not in HW_CONFLUENCE_DATA:
        logging.warning(f"[HW Confluence] {ticker} not found in storage")
        return {}
    
    data = HW_CONFLUENCE_DATA[ticker]
    
    if interval is not None:
        return data.get(interval, {"highs": [], "lows": []})
    
    return data


# =========================================================
# BATCH COMPUTATION
# =========================================================

def compute_all_hw_confluence(tickers: list[str]) -> None:
    """
    Compute and store HW confluence levels for all tickers.
    Called at startup or after data refresh.
    
    Parameters
    ----------
    tickers : List of ticker symbols
    """
    logging.info(f"[HW Confluence] Computing levels for {len(tickers)} tickers...")
    
    success_count = 0
    for i, ticker in enumerate(tickers, 1):
        try:
            levels = compute_hw_confluence_levels(ticker)
            store_hw_confluence(ticker, levels)
            success_count += 1
            
            if i % 10 == 0:
                logging.info(
                    f"[HW Confluence] Progress: {i}/{len(tickers)} tickers processed"
                )
        
        except Exception as e:
            logging.error(
                f"[HW Confluence] Failed to compute {ticker}: {e}",
                exc_info=True
            )
    
    logging.info(
        f"[HW Confluence] Complete! {success_count}/{len(tickers)} tickers processed"
    )


# =========================================================
# UTILITY
# =========================================================

def clear_hw_confluence() -> None:
    """Clear all stored HW confluence data."""
    global HW_CONFLUENCE_DATA
    HW_CONFLUENCE_DATA = {}
    logging.info("[HW Confluence] Cleared all stored levels")


def get_all_stored_tickers() -> list[str]:
    """Return list of tickers with stored HW confluence data."""
    return list(HW_CONFLUENCE_DATA.keys())


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download, download_daily_all
    
    # Test with one ticker
    tickers = ["OMNI.NS"]
    
    print("Downloading data...")
    Download(tickers, "7d")
    download_daily_all(tickers)
    
    print("\nComputing HW confluence levels...")
    compute_all_hw_confluence(tickers)
    
    print("\nRetrieving stored levels...")
    for ticker in tickers:
        levels = get_hw_confluence(ticker)
        print(f"\n{ticker}:")
        for interval in ["1d", "4h", "1h"]:
            if interval in levels:
                print(f"  {interval}:")
                print(f"    Highs: {levels[interval]['highs']}")
                print(f"    Lows: {levels[interval]['lows']}")
        print(f"  Last updated: {levels.get('last_updated')}")
