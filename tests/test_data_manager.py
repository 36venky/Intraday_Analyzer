"""
tests/test_data_manager.py
==========================
Tests for Data_Manager — DataStore (FIX #2), IncrementalEMA/VWAP (FIX #3),
tickers.py (FIX #21), get_data candle-close guard.
"""

import pytest
import pandas as pd
import numpy as np
import json
import os
from unittest.mock import patch, MagicMock


# =========================================================
# DataStore — FIX #2
# =========================================================
from Data_Manager.store import DataStore


class TestDataStore:
    def test_put_and_get(self, ohlcv_df):
        ds = DataStore()
        ds.put("IRCTC.NS", "15m", ohlcv_df)
        result = ds.get("IRCTC.NS", "15m")
        assert result is not None
        pd.testing.assert_frame_equal(result, ohlcv_df)

    def test_get_missing_returns_none(self):
        ds = DataStore()
        assert ds.get("UNKNOWN.NS", "15m") is None

    def test_all_tickers(self, ohlcv_df):
        ds = DataStore()
        ds.put("A.NS", "15m", ohlcv_df)
        ds.put("B.NS", "15m", ohlcv_df)
        assert set(ds.all_tickers()) == {"A.NS", "B.NS"}

    def test_intervals_for(self, ohlcv_df):
        ds = DataStore()
        ds.put("X.NS", "15m", ohlcv_df)
        ds.put("X.NS", "1d",  ohlcv_df)
        assert set(ds.intervals_for("X.NS")) == {"15m", "1d"}

    def test_clear(self, ohlcv_df):
        ds = DataStore()
        ds.put("A.NS", "15m", ohlcv_df)
        ds.clear()
        assert ds.all_tickers() == []

    def test_dict_style_contains(self, ohlcv_df):
        ds = DataStore()
        ds.put("A.NS", "15m", ohlcv_df)
        assert "A.NS" in ds
        assert "B.NS" not in ds

    def test_overwrite_updates_value(self, ohlcv_df, short_ohlcv_df):
        ds = DataStore()
        ds.put("A.NS", "15m", ohlcv_df)
        ds.put("A.NS", "15m", short_ohlcv_df)
        assert len(ds.get("A.NS", "15m")) == len(short_ohlcv_df)

    def test_thread_safety(self, ohlcv_df):
        """Concurrent writes from multiple threads should not corrupt state."""
        import threading
        ds = DataStore()
        errors = []

        def writer(i):
            try:
                ds.put(f"T{i}.NS", "15m", ohlcv_df)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=writer, args=(i,)) for i in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
        assert len(ds.all_tickers()) == 20


# =========================================================
# Tickers — FIX #21
# =========================================================

class TestTickers:
    def test_get_ticker_returns_list(self, tmp_path):
        """get_ticker(batch) returns symbols for that batch."""
        data = [
            {"symbol": "A.NS", "batch": 1, "active": True},
            {"symbol": "B.NS", "batch": 1, "active": True},
            {"symbol": "C.NS", "batch": 2, "active": True},
        ]
        json_file = tmp_path / "tickers.json"
        json_file.write_text(json.dumps(data))

        with patch("Data_Manager.tickers._JSON_PATH", str(json_file)):
            from Data_Manager.tickers import get_ticker, get_all_tickers
            b1 = get_ticker(1)
            b2 = get_ticker(2)
            all_t = get_all_tickers()

        assert set(b1) == {"A.NS", "B.NS"}
        assert b2 == ["C.NS"]
        assert set(all_t) == {"A.NS", "B.NS", "C.NS"}

    def test_inactive_tickers_excluded(self, tmp_path):
        data = [
            {"symbol": "A.NS", "batch": 1, "active": True},
            {"symbol": "B.NS", "batch": 1, "active": False},
        ]
        json_file = tmp_path / "tickers.json"
        json_file.write_text(json.dumps(data))

        with patch("Data_Manager.tickers._JSON_PATH", str(json_file)):
            from Data_Manager.tickers import get_all_tickers
            all_t = get_all_tickers()

        assert "B.NS" not in all_t

    def test_add_ticker_persists(self, tmp_path):
        json_file = tmp_path / "tickers.json"
        json_file.write_text("[]")

        with patch("Data_Manager.tickers._JSON_PATH", str(json_file)):
            from Data_Manager.tickers import add_ticker, get_all_tickers
            add_ticker("NEW.NS", batch=3)
            result = get_all_tickers()

        assert "NEW.NS" in result

    def test_set_active_toggles_flag(self, tmp_path):
        data = [{"symbol": "X.NS", "batch": 1, "active": True}]
        json_file = tmp_path / "tickers.json"
        json_file.write_text(json.dumps(data))

        with patch("Data_Manager.tickers._JSON_PATH", str(json_file)):
            from Data_Manager.tickers import set_active, get_all_tickers
            set_active("X.NS", False)
            assert "X.NS" not in get_all_tickers()
            set_active("X.NS", True)
            assert "X.NS" in get_all_tickers()

    def test_missing_json_returns_empty(self, tmp_path):
        missing = str(tmp_path / "does_not_exist.json")
        with patch("Data_Manager.tickers._JSON_PATH", missing):
            from Data_Manager.tickers import get_all_tickers
            assert get_all_tickers() == []


# =========================================================
# get_data candle-close guard
# =========================================================
from Data_Manager.data import get_data, MARKET_DATA

class TestGetData:
    def setup_method(self):
        MARKET_DATA.clear()

    def test_returns_none_for_missing_ticker(self):
        assert get_data("MISSING.NS", "15m") is None

    def test_returns_dataframe_when_candle_closed(self, ohlcv_df):
        """When last candle is old enough, full df should be returned."""
        MARKET_DATA["TEST.NS"] = {"15m": ohlcv_df}
        # Patch now to be well after the last candle close
        future = ohlcv_df.index[-1] + pd.Timedelta(hours=6)
        with patch("Data_Manager.data.pd.Timestamp.now", return_value=future):
            result = get_data("TEST.NS", "15m")
        assert result is not None

    def teardown_method(self):
        MARKET_DATA.pop("TEST.NS", None)
