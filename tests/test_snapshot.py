"""
tests/test_snapshot.py
======================
Tests for Dimension/snapshot.py — feature capture and EOD backfill.
All DB operations use a temporary SQLite file.
"""

import os
import sqlite3
import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
from datetime import datetime


@pytest.fixture(autouse=True)
def _patch_snapshot_db(tmp_path):
    """Redirect snapshot DB to a temp file for every test."""
    test_db = str(tmp_path / "snap_test.db")
    with patch("Dimension.snapshot._DB_PATH", test_db):
        yield test_db


import Dimension.snapshot as snap_mod


# ── minimal stubs so capture() works without real market data ──────────
_EMPTY_SERIES = pd.Series(dtype=float)


def _stub_get_data(*a, **kw):
    idx = pd.date_range("2024-01-02 09:15", periods=5, freq="15min",
                        tz="Asia/Kolkata")
    return pd.DataFrame(
        {"Open": [100]*5, "High": [105]*5, "Low": [98]*5,
         "Close": [102]*5, "Volume": [10000]*5},
        index=idx,
    )


class TestCapture:
    def test_returns_dict(self):
        with patch("Dimension.snapshot.get_data", _stub_get_data), \
             patch("Dimension.snapshot.EMA", return_value=_EMPTY_SERIES), \
             patch("Dimension.snapshot.VWAP", return_value=_EMPTY_SERIES), \
             patch("Dimension.snapshot.volume_ratio", return_value=None), \
             patch("Dimension.snapshot.is_fluctuation", return_value=0.0), \
             patch("Dimension.snapshot.smooth", return_value=0.0), \
             patch("Dimension.snapshot.get_confirmed_swings", return_value=[]), \
             patch("Dimension.snapshot.get_common_ranges",
                   return_value={"highs": [], "lows": []}):
            row = snap_mod.capture("IRCTC.NS", strategy="test_snap",
                                   signal="BUY", price=845.5)
        assert isinstance(row, dict)
        assert row["ticker"]   == "IRCTC.NS"
        assert row["signal"]   == "BUY"
        assert row["price"]    == pytest.approx(845.5)

    def test_row_written_to_db(self):
        with patch("Dimension.snapshot.get_data", _stub_get_data), \
             patch("Dimension.snapshot.EMA", return_value=_EMPTY_SERIES), \
             patch("Dimension.snapshot.VWAP", return_value=_EMPTY_SERIES), \
             patch("Dimension.snapshot.volume_ratio", return_value=None), \
             patch("Dimension.snapshot.is_fluctuation", return_value=0.0), \
             patch("Dimension.snapshot.smooth", return_value=0.0), \
             patch("Dimension.snapshot.get_confirmed_swings", return_value=[]), \
             patch("Dimension.snapshot.get_common_ranges",
                   return_value={"highs": [], "lows": []}):
            snap_mod.capture("TCS.NS", strategy="test_snap2",
                             signal="SELL", price=3500.0)

        rows = snap_mod.fetch("test_snap2", ticker="TCS.NS")
        assert len(rows) == 1
        assert rows[0]["signal"] == "SELL"

    def test_c1_c2_null_at_capture_time(self):
        with patch("Dimension.snapshot.get_data", _stub_get_data), \
             patch("Dimension.snapshot.EMA", return_value=_EMPTY_SERIES), \
             patch("Dimension.snapshot.VWAP", return_value=_EMPTY_SERIES), \
             patch("Dimension.snapshot.volume_ratio", return_value=None), \
             patch("Dimension.snapshot.is_fluctuation", return_value=0.0), \
             patch("Dimension.snapshot.smooth", return_value=0.0), \
             patch("Dimension.snapshot.get_confirmed_swings", return_value=[]), \
             patch("Dimension.snapshot.get_common_ranges",
                   return_value={"highs": [], "lows": []}):
            row = snap_mod.capture("X.NS", strategy="test_snap3",
                                   signal="BUY")
        # c1 and c2 are filled at EOD, never at capture time
        assert row["c1_type"]    is None
        assert row["c2_type"]    is None
        assert row["c1_body_pct"] is None
        assert row["c2_body_pct"] is None


class TestFetch:
    def test_returns_empty_for_unknown_strategy(self):
        rows = snap_mod.fetch("strategy_that_never_existed")
        assert rows == []

    def test_limit_respected(self):
        with patch("Dimension.snapshot.get_data", _stub_get_data), \
             patch("Dimension.snapshot.EMA", return_value=_EMPTY_SERIES), \
             patch("Dimension.snapshot.VWAP", return_value=_EMPTY_SERIES), \
             patch("Dimension.snapshot.volume_ratio", return_value=None), \
             patch("Dimension.snapshot.is_fluctuation", return_value=0.0), \
             patch("Dimension.snapshot.smooth", return_value=0.0), \
             patch("Dimension.snapshot.get_confirmed_swings", return_value=[]), \
             patch("Dimension.snapshot.get_common_ranges",
                   return_value={"highs": [], "lows": []}):
            for _ in range(10):
                snap_mod.capture("L.NS", strategy="limit_test", signal="BUY")

        rows = snap_mod.fetch("limit_test", limit=3)
        assert len(rows) <= 3
