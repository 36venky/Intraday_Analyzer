"""
tests/conftest.py
=================
Shared fixtures for the entire test suite.
"""

import os
import sys
import pandas as pd
import numpy as np
import pytest

# Ensure the project root is importable in all test processes
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


# =========================================================
# OHLCV DATAFRAME FACTORIES
# =========================================================

def _make_ohlcv(n: int = 100, seed: int = 42) -> pd.DataFrame:
    rng    = np.random.default_rng(seed)
    closes = 1000.0 + np.cumsum(rng.normal(0, 5, n))
    opens  = closes + rng.normal(0, 2, n)
    highs  = np.maximum(opens, closes) + rng.uniform(1, 10, n)
    lows   = np.minimum(opens, closes) - rng.uniform(1, 10, n)
    vols   = rng.integers(10_000, 100_000, n).astype(float)

    idx = pd.date_range(
        "2024-01-02 09:15", periods=n, freq="15min",
        tz="Asia/Kolkata",
    )
    return pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows,
         "Close": closes, "Volume": vols},
        index=idx,
    )


@pytest.fixture
def ohlcv_df():
    return _make_ohlcv(120)


@pytest.fixture
def short_ohlcv_df():
    return _make_ohlcv(10)


@pytest.fixture
def multi_day_ohlcv():
    """Two full trading days (26 × 15m bars each)."""
    rng    = np.random.default_rng(7)
    n      = 52
    closes = 500.0 + np.cumsum(rng.normal(0, 3, n))
    opens  = closes + rng.normal(0, 1, n)
    highs  = np.maximum(opens, closes) + rng.uniform(0.5, 5, n)
    lows   = np.minimum(opens, closes) - rng.uniform(0.5, 5, n)
    vols   = rng.integers(5_000, 50_000, n).astype(float)
    idx    = pd.date_range(
        "2024-01-02 09:15", periods=n, freq="15min",
        tz="Asia/Kolkata",
    )
    return pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows,
         "Close": closes, "Volume": vols},
        index=idx,
    )


@pytest.fixture
def tmp_db(tmp_path):
    """Return a path to a temporary SQLite DB file."""
    return str(tmp_path / "test.db")
