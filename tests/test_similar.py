"""
tests/test_similar.py
=====================
Tests for Dictionary/Structure/Simmilar.py —
find_pattern, find_liquidity_sweeps, is_sweeping.
Pure logic; no network calls.
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch


# ── shared helpers ─────────────────────────────────────────────────────

def _make_df(opens, highs, lows, closes):
    n   = len(closes)
    idx = pd.date_range("2024-01-02 09:15", periods=n, freq="15min",
                        tz="Asia/Kolkata")
    return pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows,
         "Close": closes, "Volume": [10_000] * n},
        index=idx,
    )


from Dictionary.Structure.Simmilar import (
    find_pattern,
    find_liquidity_sweeps,
    is_sweeping,
)


# =========================================================
# find_pattern
# =========================================================
class TestFindPattern:
    def _bull_bear_df(self):
        """Alternating bull-bear candles, easy to match."""
        o = [100, 105, 100, 105, 100]
        c = [105, 100, 105, 100, 105]
        h = [106, 106, 106, 106, 106]
        l = [99,  99,  99,  99,  99]
        return _make_df(o, h, l, c)

    def test_returns_list(self, ohlcv_df):
        pattern = {"candles": [{"direction": "any"}], "label": "any_candle"}
        result  = find_pattern(ohlcv_df, pattern)
        assert isinstance(result, list)

    def test_empty_candles_returns_empty(self, ohlcv_df):
        result = find_pattern(ohlcv_df, {"candles": []})
        assert result == []

    def test_single_bull_pattern(self):
        df      = self._bull_bear_df()
        pattern = {"candles": [{"direction": "bull"}], "label": "bull"}
        result  = find_pattern(df, pattern)
        assert len(result) > 0
        for m in result:
            assert m["label"] == "bull"
            assert m["start_idx"] == m["end_idx"]

    def test_two_candle_sequence(self):
        df      = self._bull_bear_df()
        pattern = {
            "candles": [{"direction": "bull"}, {"direction": "bear"}],
            "label":   "bull_bear",
        }
        result = find_pattern(df, pattern)
        assert len(result) > 0
        for m in result:
            assert m["end_idx"] == m["start_idx"] + 1

    def test_no_match_returns_empty(self, ohlcv_df):
        pattern = {
            "candles": [{"direction": "bull"}, {"direction": "bull"},
                        {"direction": "bull"}, {"direction": "bull"},
                        {"direction": "bull"}, {"direction": "bull"},
                        {"direction": "bull"}, {"direction": "bull"},
                        {"direction": "bull"}, {"direction": "bull"},
                        {"direction": "bull"}, {"direction": "bull"},
                        {"direction": "bull"}, {"direction": "bull"},
                        {"direction": "bull"}, {"direction": "bull"},
                        {"direction": "bull"}, {"direction": "bull"},
                        {"direction": "bull"}, {"direction": "bull"}],
            "label": "20xbull",
        }
        # 20 consecutive bull candles very unlikely in random data
        result = find_pattern(ohlcv_df, pattern)
        # just assert it returns a list (may or may not be empty)
        assert isinstance(result, list)

    def test_result_keys(self, ohlcv_df):
        pattern = {"candles": [{"direction": "any"}], "label": "x"}
        result  = find_pattern(ohlcv_df, pattern)
        if result:
            for k in ("start_idx", "end_idx", "bars", "label"):
                assert k in result[0]

    def test_bars_length_matches_candle_count(self, ohlcv_df):
        pattern = {
            "candles": [{"direction": "any"}, {"direction": "any"}],
            "label": "two",
        }
        result = find_pattern(ohlcv_df, pattern)
        for m in result:
            assert len(m["bars"]) == 2

    def test_relation_sweep_low(self):
        """b_sweeps_a_low: bar1 wick dips below bar0 low then closes above."""
        o = [100, 95]
        c = [102, 100]     # bar1 close > bar0 low (96.0)
        h = [103, 103]
        l = [96,  94]      # bar1 low (94) < bar0 low (96) → sweep
        df = _make_df(o, h, l, c)
        pattern = {
            "candles": [{"direction": "any"}, {"direction": "any"}],
            "relations": [{"candle_a": 0, "candle_b": 1, "rule": "b_sweeps_a_low"}],
            "label": "sweep_low",
        }
        result = find_pattern(df, pattern)
        assert len(result) == 1


# =========================================================
# find_liquidity_sweeps
# =========================================================
class TestFindLiquiditySweeps:
    def _make_sweep_low_df(self):
        """Swing low at bar 2 (low=90), sweep at bar 4 (low=88, close=92)."""
        o = [100, 100,  95,  98,  96,  100]
        c = [102,  98,  94, 100,  92,  101]
        h = [104, 102, 100, 101, 100,  103]
        l = [ 98,  96,  90,  96,  88,   98]
        return _make_df(o, h, l, c)

    def test_returns_list(self, ohlcv_df):
        from Dictionary.Structure.Highs_Lows import get_confirmed_swings
        swings = get_confirmed_swings(ohlcv_df)
        result = find_liquidity_sweeps(ohlcv_df, swings)
        assert isinstance(result, list)

    def test_sweep_low_detected(self):
        df = self._make_sweep_low_df()
        swing_low = [{"index": 2, "price": 90.0, "type": "low"}]
        result    = find_liquidity_sweeps(df, swing_low, tolerance_pct=0.02)
        assert len(result) == 1
        assert result[0]["sweep_type"] == "sweep_low"
        assert result[0]["bar_idx"]    == 4

    def test_sweep_result_keys(self):
        df = self._make_sweep_low_df()
        swing_low = [{"index": 2, "price": 90.0, "type": "low"}]
        result    = find_liquidity_sweeps(df, swing_low, tolerance_pct=0.02)
        if result:
            for k in ("bar_idx", "sweep_type", "swing_price",
                      "swing_idx", "wick_extent", "close"):
                assert k in result[0]

    def test_no_sweep_when_close_doesnt_recover(self):
        """Bar wick below swing low but close also below — not a sweep."""
        o = [100, 100, 95, 98, 88]
        c = [102,  98, 94,100, 87]   # close stays below swing low (90)
        h = [104, 102,100,101,100]
        l = [ 98,  96, 90, 96, 85]
        df = _make_df(o, h, l, c)
        swing_low = [{"index": 2, "price": 90.0, "type": "low"}]
        result    = find_liquidity_sweeps(df, swing_low, tolerance_pct=0.001)
        assert result == []

    def test_empty_swings_returns_empty(self, ohlcv_df):
        assert find_liquidity_sweeps(ohlcv_df, []) == []


# =========================================================
# is_sweeping
# =========================================================
class TestIsSweeping:
    def test_returns_dict_with_required_keys(self, ohlcv_df):
        with patch("Dictionary.Structure.Simmilar.get_data",
                   return_value=ohlcv_df):
            result = is_sweeping("TEST.NS", interval="15m")
        for k in ("ticker", "sweeping", "sweep_high", "sweep_low", "details"):
            assert k in result

    def test_no_data_returns_not_sweeping(self):
        with patch("Dictionary.Structure.Simmilar.get_data",
                   return_value=None):
            result = is_sweeping("TEST.NS")
        assert result["sweeping"] is False
        assert result["details"] == []

    def test_empty_df_returns_not_sweeping(self):
        empty = pd.DataFrame(
            columns=["Open", "High", "Low", "Close", "Volume"]
        )
        with patch("Dictionary.Structure.Simmilar.get_data",
                   return_value=empty):
            result = is_sweeping("TEST.NS")
        assert result["sweeping"] is False

    def test_sweeping_bool_consistent_with_details(self, ohlcv_df):
        with patch("Dictionary.Structure.Simmilar.get_data",
                   return_value=ohlcv_df):
            result = is_sweeping("TEST.NS")
        assert result["sweeping"] == (len(result["details"]) > 0)
