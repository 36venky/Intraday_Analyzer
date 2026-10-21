"""
tests/test_fvg.py
=================
Tests for Dictionary/Structure/FVG.py — Fair Value Gap detection.
"""

import pytest
import pandas as pd
import numpy as np

from Dictionary.Structure.FVG import detect_fvg, active_fvg, _check_mitigation


# ── helpers ────────────────────────────────────────────────────────────

def _make_df(opens, highs, lows, closes, tz="Asia/Kolkata"):
    n   = len(closes)
    idx = pd.date_range("2024-01-02 09:15", periods=n, freq="15min", tz=tz)
    return pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows, "Close": closes},
        index=idx,
    )


def _bullish_fvg_df():
    """
    Candle pattern:  bar0-high=100, bar2-low=105  →  bullish FVG 100–105.
    bar0: H=100, bar2: L=105  (gap between bar0 high and bar2 low)
    """
    o = [95,  100, 106]
    h = [100, 110, 112]
    l = [93,  98,  105]
    c = [98,  108, 110]
    return _make_df(o, h, l, c)


def _bearish_fvg_df():
    """
    bar0-low=100, bar2-high=95  →  bearish FVG 95–100.
    """
    o = [105, 100, 93]
    h = [108, 102, 95]
    l = [100, 96,  88]
    c = [102, 97,  90]
    return _make_df(o, h, l, c)


# =========================================================
# detect_fvg
# =========================================================
class TestDetectFVG:
    def test_returns_dataframe(self, ohlcv_df):
        result = detect_fvg(ohlcv_df)
        assert isinstance(result, pd.DataFrame)

    def test_too_short_returns_empty(self):
        tiny = _make_df([1, 2], [1.5, 2.5], [0.5, 1.5], [1.2, 2.2])
        assert detect_fvg(tiny).empty

    def test_none_returns_empty(self):
        assert detect_fvg(None).empty

    def test_bullish_fvg_detected(self):
        df     = _bullish_fvg_df()
        result = detect_fvg(df, mitigated=False)
        assert not result.empty
        bull   = result[result["Direction"] == "Bullish"]
        assert len(bull) >= 1

    def test_bearish_fvg_detected(self):
        df     = _bearish_fvg_df()
        result = detect_fvg(df, mitigated=False)
        assert not result.empty
        bear   = result[result["Direction"] == "Bearish"]
        assert len(bear) >= 1

    def test_top_always_greater_than_bottom(self, ohlcv_df):
        result = detect_fvg(ohlcv_df)
        if not result.empty:
            assert (result["Top"] > result["Bottom"]).all()

    def test_columns_present_without_mitigation(self, ohlcv_df):
        result = detect_fvg(ohlcv_df, mitigated=False)
        if not result.empty:
            for col in ("Timestamp", "Direction", "Top", "Bottom"):
                assert col in result.columns

    def test_mitigation_columns_present(self, ohlcv_df):
        result = detect_fvg(ohlcv_df, mitigated=True)
        if not result.empty:
            assert "Mitigated"    in result.columns
            assert "Mitigated_At" in result.columns

    def test_direction_only_bullish_bearish(self, ohlcv_df):
        result = detect_fvg(ohlcv_df)
        if not result.empty:
            assert set(result["Direction"]).issubset({"Bullish", "Bearish"})

    def test_timestamp_is_datetime(self, ohlcv_df):
        result = detect_fvg(ohlcv_df, mitigated=False)
        if not result.empty:
            assert pd.api.types.is_datetime64_any_dtype(
                result["Timestamp"]
            ) or hasattr(result["Timestamp"].iloc[0], "hour")

    def test_sorted_by_timestamp(self, ohlcv_df):
        result = detect_fvg(ohlcv_df, mitigated=False)
        if len(result) > 1:
            ts = result["Timestamp"].values
            assert (ts[:-1] <= ts[1:]).all(), "FVGs should be sorted by Timestamp"


# =========================================================
# active_fvg
# =========================================================
class TestActiveFVG:
    def test_returns_only_unmitigated(self, ohlcv_df):
        full   = detect_fvg(ohlcv_df, mitigated=True)
        active = active_fvg(full)
        if "Mitigated" in full.columns and not active.empty:
            assert (active["Mitigated"] == False).all()  # noqa: E712

    def test_empty_input_returns_empty(self):
        assert active_fvg(pd.DataFrame()).empty

    def test_no_mitigated_column_returns_all(self, ohlcv_df):
        """If Mitigated column is absent, active_fvg returns all rows."""
        df_no_mit = detect_fvg(ohlcv_df, mitigated=False)
        result    = active_fvg(df_no_mit)
        if not df_no_mit.empty:
            assert len(result) == len(df_no_mit)

    def test_active_count_lte_total(self, ohlcv_df):
        full   = detect_fvg(ohlcv_df, mitigated=True)
        active = active_fvg(full)
        assert len(active) <= len(full)


# =========================================================
# Mitigation logic
# =========================================================
class TestCheckMitigation:
    def test_bullish_fvg_mitigated_when_price_retraces(self):
        """
        Bullish FVG: Bottom=100, Top=105.
        Price later closes at 99 (≤ Bottom) → mitigated.
        """
        # 5 bars: FVG forms at bar 2, bar 4 closes below bottom
        o = [95,  100, 106, 108, 100]
        h = [100, 110, 112, 110, 105]
        l = [93,   98, 105, 106,  98]
        c = [98,  108, 110, 109,  99]
        df     = _make_df(o, h, l, c)
        result = detect_fvg(df, mitigated=True)
        bull   = result[result["Direction"] == "Bullish"]
        if not bull.empty:
            assert bull["Mitigated"].iloc[0] is True or \
                   bool(bull["Mitigated"].iloc[0])

    def test_unmitigated_fvg_stays_active(self):
        """FVG that price never retraces into should stay unmitigated."""
        o = [95,  100, 106, 108, 109]
        h = [100, 110, 112, 112, 113]
        l = [93,   98, 105, 106, 107]
        c = [98,  108, 110, 111, 112]
        df     = _make_df(o, h, l, c)
        result = detect_fvg(df, mitigated=True)
        bull   = result[result["Direction"] == "Bullish"]
        if not bull.empty:
            assert bull["Mitigated"].iloc[0] is False or \
                   not bool(bull["Mitigated"].iloc[0])
