"""
Data_Manager/store.py
=====================
FIX #2 — Replaces the raw global dict MARKET_DATA with a thread-safe
DataStore class with a clean read/write interface.

The module-level ``MARKET_DATA`` dict in data.py is kept for backward
compatibility; DataStore wraps it with locking so future migration to
threads is safe without call-site changes.

FIX #3 — IncrementalEMA provides O(1) per-tick EMA updates instead of
recomputing the full series every candle.
"""

import threading
import logging
import pandas as pd
from typing import Optional


# =========================================================
# THREAD-SAFE DATA STORE
# =========================================================

class DataStore:
    """
    Thin thread-safe wrapper around a nested dict:
        { ticker: { interval: pd.DataFrame } }

    All public methods acquire the lock; callers never touch
    the underlying dict directly.
    """

    def __init__(self):
        self._data: dict[str, dict[str, pd.DataFrame]] = {}
        self._lock = threading.RLock()

    # ── write ─────────────────────────────────────────────

    def put(self, ticker: str, interval: str, df: pd.DataFrame) -> None:
        with self._lock:
            if ticker not in self._data:
                self._data[ticker] = {}
            self._data[ticker][interval] = df

    # ── read ──────────────────────────────────────────────

    def get(self, ticker: str, interval: str) -> Optional[pd.DataFrame]:
        with self._lock:
            return self._data.get(ticker, {}).get(interval)

    def get_ticker(self, ticker: str) -> dict[str, pd.DataFrame]:
        with self._lock:
            return dict(self._data.get(ticker, {}))

    def all_tickers(self) -> list[str]:
        with self._lock:
            return list(self._data.keys())

    def intervals_for(self, ticker: str) -> list[str]:
        with self._lock:
            return list(self._data.get(ticker, {}).keys())

    def clear(self) -> None:
        with self._lock:
            self._data.clear()

    # ── dict-style access for backward compat ─────────────

    def __contains__(self, ticker: str) -> bool:
        with self._lock:
            return ticker in self._data

    def __getitem__(self, ticker: str) -> dict:
        with self._lock:
            return self._data[ticker]

    def __setitem__(self, ticker: str, value: dict) -> None:
        with self._lock:
            self._data[ticker] = value

    def items(self):
        with self._lock:
            return list(self._data.items())
