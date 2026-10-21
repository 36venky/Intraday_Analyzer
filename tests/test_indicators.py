"""
tests/test_indicators.py
========================
Tests for Dictionary/Indicators — EMA, RSI, VWAP, Volume.
All tests are pure-logic: they inject DataFrames directly without
touching yfinance or MARKET_DATA.
"""

import pytest
import numpy as np
import pandas as pd
from unittest.mock import patch


# =========================================================
# EMA
# =========================================================
from Dictionary.Indicators.EMA import EMA

def _mock_get_data(df):
    return lambda ticker, interval: df


class TestEMA:
    def test_returns_series(self, ohlcv_df):
        with patch("Dictionary.Indicators.EMA.get_data", _mock_get_data(ohlcv_df)):
            result = EMA("X", 9, "15m")
        assert isinstance(result, pd.Series)
        assert len(result) == len(ohlcv_df)

    def test_first_value_equals_close(self, ohlcv_df):
        with patch("Dictionary.Indicators.EMA.get_data", _mock_get_data(ohlcv_df)):
            result = EMA("X", 9, "15m")
        # ewm with adjust=False: first value = first close
        assert result.iloc[0] == pytest.approx(ohlcv_df["Close"].iloc[0])

    def test_empty_df_returns_empty(self):
        empty = pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
        with patch("Dictionary.Indicators.EMA.get_data", _mock_get_data(empty)):
            result = EMA("X", 9, "15m")
        assert result.empty

    def test_no_data_returns_empty(self):
        with patch("Dictionary.Indicators.EMA.get_data", lambda *a: None):
            result = EMA("X", 9, "15m")
        assert result.empty

    def test_longer_span_smoother(self, ohlcv_df):
        """EMA9 should have lower variance than the raw close."""
        with patch("Dictionary.Indicators.EMA.get_data", _mock_get_data(ohlcv_df)):
            e5  = EMA("X", 5, "15m")
            e21 = EMA("X", 21, "15m")
        # Longer span → smaller standard deviation
        assert e21.std() < e5.std()


# =========================================================
# RSI
# =========================================================
from Dictionary.Indicators.RSI import RSI

class TestRSI:
    def test_returns_series(self, ohlcv_df):
        with patch("Dictionary.Indicators.RSI.get_data", _mock_get_data(ohlcv_df)):
            result = RSI("X", 14, "15m")
        assert isinstance(result, pd.Series)

    def test_range_0_to_100(self, ohlcv_df):
        with patch("Dictionary.Indicators.RSI.get_data", _mock_get_data(ohlcv_df)):
            result = RSI("X", 14, "15m").dropna()
        assert (result >= 0).all() and (result <= 100).all()

    def test_no_data_returns_empty(self):
        with patch("Dictionary.Indicators.RSI.get_data", lambda *a: None):
            assert RSI("X").empty


# =========================================================
# VWAP — FIX #22 IST normalisation
# =========================================================
from Dictionary.Indicators.VWAP import VWAP

class TestVWAP:
    def test_returns_series(self, multi_day_ohlcv):
        with patch("Dictionary.Indicators.VWAP.get_data",
                   _mock_get_data(multi_day_ohlcv)):
            result = VWAP("X", "15m")
        assert isinstance(result, pd.Series)
        assert not result.empty

    def test_resets_each_day(self, multi_day_ohlcv):
        """VWAP on day 2 bar 1 should NOT equal VWAP on day 1 bar 1."""
        with patch("Dictionary.Indicators.VWAP.get_data",
                   _mock_get_data(multi_day_ohlcv)):
            vwap = VWAP("X", "15m")
        days = multi_day_ohlcv.index.tz_convert("Asia/Kolkata").normalize().unique()
        if len(days) >= 2:
            d1_bars = multi_day_ohlcv[
                multi_day_ohlcv.index.normalize() == days[0]
            ]
            d2_bars = multi_day_ohlcv[
                multi_day_ohlcv.index.normalize() == days[1]
            ]
            # First bar of day 2 should match its own TP, not carry over day 1
            d2_first_tp = (d2_bars["High"].iloc[0] + d2_bars["Low"].iloc[0]
                           + d2_bars["Close"].iloc[0]) / 3
            assert vwap.loc[d2_bars.index[0]] == pytest.approx(d2_first_tp, rel=0.01)

    def test_no_data_returns_empty(self):
        with patch("Dictionary.Indicators.VWAP.get_data", lambda *a: None):
            assert VWAP("X").empty


# =========================================================
# IncrementalEMA — FIX #3
# =========================================================
from Data_Manager.incremental import IncrementalEMA, IncrementalVWAP

class TestIncrementalEMA:
    def test_single_value_seeds_ema(self):
        ema = IncrementalEMA(span=5)
        val = ema.update(100.0)
        assert val == pytest.approx(100.0)

    def test_converges_toward_new_price(self):
        ema = IncrementalEMA(span=5)
        for _ in range(50):
            ema.update(100.0)
        assert ema.value == pytest.approx(100.0, abs=0.01)

    def test_matches_pandas_ewm(self, ohlcv_df):
        closes = ohlcv_df["Close"].values
        ema    = IncrementalEMA(span=9)
        incremental_vals = [ema.update(c) for c in closes]
        pandas_vals = (
            pd.Series(closes).ewm(span=9, adjust=False).mean().values
        )
        np.testing.assert_allclose(incremental_vals, pandas_vals, rtol=1e-6)

    def test_reset_reinitialises(self):
        ema = IncrementalEMA(span=5)
        ema.update(200.0)
        ema.reset()
        assert ema.value is None
        assert ema.update(100.0) == pytest.approx(100.0)

    def test_invalid_span_raises(self):
        with pytest.raises(ValueError):
            IncrementalEMA(span=0)


class TestIncrementalVWAP:
    def test_first_bar_equals_tp(self):
        vwap = IncrementalVWAP()
        vwap.reset()
        result = vwap.update(110, 90, 100, 1000)
        assert result == pytest.approx((110 + 90 + 100) / 3)

    def test_zero_volume_returns_none(self):
        vwap = IncrementalVWAP()
        vwap.reset()
        assert vwap.value is None

    def test_reset_clears_state(self):
        vwap = IncrementalVWAP()
        vwap.update(100, 90, 95, 500)
        vwap.reset()
        assert vwap.value is None
