"""
tests/test_strategy.py
======================
Tests for Strategy layer — pure logic only, no network calls.
Covers Breakout helpers, Regression dedup guard, FiveEMA candle check.
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock


# =========================================================
# Breakout — _apply_5m_confirmation (pure function)
# =========================================================
from Strategy.Breakout import _apply_5m_confirmation


class TestApply5mConfirmation:
    def _entry(self, bo_type, bo_high=None, bd_low=None,
               prev_high=105.0, prev_low=95.0):
        e = {
            "ticker": "X.NS", "type": bo_type,
            "prev_high": prev_high, "prev_low": prev_low,
            "event_time": "10:00", "r2": 0.85,
        }
        if bo_type == "BULL":
            e["bo_high"] = bo_high or 106.0
        else:
            e["bd_low"]  = bd_low  or 94.0
        return e

    def _candle(self, close):
        return {"open": 100.0, "high": 110.0, "low": 90.0,
                "close": close, "volume": 5000, "time": "10:05"}

    def test_bull_close_above_bo_high_is_buy(self):
        entry   = self._entry("BULL", bo_high=106.0)
        candles = {"X.NS": self._candle(107.0)}
        results = _apply_5m_confirmation([entry], candles)
        assert results[0]["final_signal"] == "BUY"

    def test_bull_close_below_prev_high_is_sell(self):
        entry   = self._entry("BULL", bo_high=106.0)
        candles = {"X.NS": self._candle(103.0)}
        results = _apply_5m_confirmation([entry], candles)
        assert results[0]["final_signal"] == "SELL"

    def test_bull_close_between_is_consolidating(self):
        entry   = self._entry("BULL", bo_high=106.0, prev_high=105.0)
        candles = {"X.NS": self._candle(105.5)}
        results = _apply_5m_confirmation([entry], candles)
        assert results[0]["final_signal"] == "CONSOLIDATING"

    def test_bear_close_below_bd_low_is_sell(self):
        entry   = self._entry("BEAR", bd_low=94.0)
        candles = {"X.NS": self._candle(93.0)}
        results = _apply_5m_confirmation([entry], candles)
        assert results[0]["final_signal"] == "SELL"

    def test_bear_close_above_prev_low_is_buy(self):
        entry   = self._entry("BEAR", bd_low=94.0, prev_low=95.0)
        candles = {"X.NS": self._candle(96.0)}
        results = _apply_5m_confirmation([entry], candles)
        assert results[0]["final_signal"] == "BUY"

    def test_no_candle_data_is_consolidating(self):
        entry   = self._entry("BULL", bo_high=106.0)
        results = _apply_5m_confirmation([entry], {"X.NS": None})
        assert results[0]["final_signal"] == "CONSOLIDATING"

    def test_multiple_entries_processed(self):
        entries = [
            self._entry("BULL", bo_high=106.0),
            {**self._entry("BEAR", bd_low=94.0), "ticker": "Y.NS"},
        ]
        candles = {
            "X.NS": self._candle(107.0),
            "Y.NS": self._candle(93.0),
        }
        results = _apply_5m_confirmation(entries, candles)
        assert results[0]["final_signal"] == "BUY"
        assert results[1]["final_signal"] == "SELL"


# =========================================================
# FiveEMA — _is_strong_bullish helper
# =========================================================
from Strategy.FiveEMA import _is_strong_bullish

class TestIsStrongBullish:
    def _row(self, o, h, l, c):
        return pd.Series({"Open": o, "High": h, "Low": l, "Close": c})

    def test_strong_bull(self):
        # body = 8, range = 10 → 80% body
        assert _is_strong_bullish(self._row(100, 110, 100, 108)) == True  # noqa: E712

    def test_bearish_candle(self):
        assert _is_strong_bullish(self._row(108, 110, 100, 100)) == False  # noqa: E712

    def test_doji(self):
        assert _is_strong_bullish(self._row(100, 105, 95, 100.1)) == False  # noqa: E712

    def test_flat_candle(self):
        # high == low → denominator 0 → should return False
        assert _is_strong_bullish(self._row(100, 100, 100, 100)) == False  # noqa: E712


# =========================================================
# Regression — deduplication via SignalState
# =========================================================
from Dependencies.Features.Initializer import SignalState

class TestSignalState:
    def test_has_fired_false_initially(self):
        s = SignalState()
        assert s.has_fired("strat", "TICKER", "BUY") is False

    def test_record_then_has_fired(self):
        s = SignalState()
        s.record("strat", "TICKER", "BUY")
        assert s.has_fired("strat", "TICKER", "BUY") is True

    def test_different_signal_not_fired(self):
        s = SignalState()
        s.record("strat", "TICKER", "BUY")
        assert s.has_fired("strat", "TICKER", "SELL") is False

    def test_reset_single_ticker(self):
        s = SignalState()
        s.record("strat", "TICKER", "BUY")
        s.reset("strat", "TICKER")
        assert s.has_fired("strat", "TICKER", "BUY") is False

    def test_reset_all(self):
        s = SignalState()
        s.record("strat", "A", "BUY")
        s.record("strat", "B", "SELL")
        s.reset_all()
        assert s.has_fired("strat", "A", "BUY") is False
        assert s.has_fired("strat", "B", "SELL") is False

    def test_cross_strategy_isolation(self):
        s = SignalState()
        s.record("strat1", "TICKER", "BUY")
        assert s.has_fired("strat2", "TICKER", "BUY") is False
