"""
Dashboard/Features/fetch_clean_data.py
=======================================
FIX #20 — Dashboard was calling yf.download() independently while the
           analyzer processes were also hitting Yahoo Finance every 15 min
           for the same tickers, doubling the rate-limit pressure.

Now tries MARKET_DATA first (populated by the analyzer process).
Falls back to a live yfinance fetch only when MARKET_DATA has no data
for that ticker+interval (e.g. dashboard is opened stand-alone).
"""

import streamlit as st
import sys
import os
import yfinance as yf
import pandas as pd

# Ensure project root is importable
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

_IST = "Asia/Kolkata"


def _from_market_data(ticker: str, interval: str) -> pd.DataFrame | None:
    """
    Attempt to read from the in-process MARKET_DATA dict.
    Returns None if the data is unavailable (e.g. stand-alone dashboard).
    """
    try:
        from Data_Manager.data import MARKET_DATA
        df = MARKET_DATA.get(ticker, {}).get(interval)
        if df is not None and not df.empty:
            return df.copy()
    except Exception:
        pass
    return None


def _from_yfinance(ticker: str, interval: str, period: str) -> pd.DataFrame | None:
    """Live fallback — fetches from Yahoo Finance and normalises."""
    try:
        df = yf.download(
            ticker, interval=interval, period=period,
            progress=False, auto_adjust=True,
        )
    except Exception:
        return None

    if df is None or df.empty:
        return None

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df[['Open', 'High', 'Low', 'Close']].copy()

    try:
        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC")
        df.index = df.index.tz_convert(_IST)
    except Exception:
        try:
            df.index = df.index.tz_localize('UTC').tz_convert(_IST)
        except Exception:
            pass

    df = df.between_time("09:15", "15:30")
    df = df.apply(pd.to_numeric, errors='coerce').dropna()
    return df if not df.empty else None


@st.cache_data(ttl=15)
def fetch_clean_data(ticker: str, interval: str, period: str) -> pd.DataFrame | None:
    """
    Return OHLC data for the dashboard.
    Priority: MARKET_DATA (shared with analyzer) → yfinance live fetch.
    Cache TTL=15s so repeated Streamlit reruns don't re-fetch unnecessarily.
    """
    df = _from_market_data(ticker, interval)
    if df is not None:
        return df
    return _from_yfinance(ticker, interval, period)
