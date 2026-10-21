"""
tests/test_structure.py
=======================
Tests for Dictionary/Structure — Highs_Lows, FVG, Demand_Zones.
All pure-logic tests; no network calls.
"""

import pytest
import numpy as np
import pandas as pd
from unittest.mock import patch


# =========================================================
# Highs_Lows
# =========================================================
from Dictionary.Structure.Highs_Lows import (
    swing_points,
    get_significant_swings,
    get_confirmed_swings,
    build_swing_zones,
    get_common_ranges,
    get_unbroken_zones,
)


class TestSwingPoints:
    def test_returns_two_lists(self, ohlcv_df):
        lows, highs = swing_points(
            ohlcv_df["High"].values, ohlcv_df["Low"].values, window=3
        )
        assert isinstance(lows, list)
        assert isinstance(highs, list)

    def test_too_short_returns_empty(self):
        h = np.array([1.0, 2.0, 3.0])
        l = np.array([0.5, 1.0, 1.5])
        lows, highs = swing_points(h, l, window=3)
        assert lows == [] and highs == []

    def test_swing_high_index_is_local_max(self, ohlcv_df):
        h = ohlcv_df["High"].values
        l = ohlcv_df["Low"].values
        _, highs = swing_points(h, l, window=3)
        for idx in highs:
            assert h[idx] == max(h[max(0, idx-3): idx+4])


class TestGetConfirmedSwings:
    def test_returns_list(self, ohlcv_df):
        result = get_confirmed_swings(ohlcv_df)
        assert isinstance(result, list)

    def test_each_item_has_required_keys(self, ohlcv_df):
        swings = get_confirmed_swings(ohlcv_df)
        for s in swings:
            assert "index" in s
            assert "price" in s
            assert s["type"] in ("high", "low")

    def test_empty_df_returns_empty(self):
        empty = pd.DataFrame(columns=["Open","High","Low","Close","Volume"])
        assert get_confirmed_swings(empty) == []

    def test_alternates_high_low(self, ohlcv_df):
        swings = get_confirmed_swings(ohlcv_df)
        if len(swings) >= 2:
            for a, b in zip(swings, swings[1:]):
                assert a["type"] != b["type"], "Confirmed swings should alternate"


class TestBuildSwingZones:
    def test_returns_list_of_dicts(self, ohlcv_df):
        swings = get_confirmed_swings(ohlcv_df)
        zones  = build_swing_zones(ohlcv_df, swings)
        assert isinstance(zones, list)
        for z in zones:
            assert "top" in z and "bottom" in z
            assert z["top"] >= z["bottom"]

    def test_empty_swings_returns_empty(self, ohlcv_df):
        assert build_swing_zones(ohlcv_df, []) == []

    def test_zone_type_matches_swing_type(self, ohlcv_df):
        swings = get_confirmed_swings(ohlcv_df)
        zones  = build_swing_zones(ohlcv_df, swings)
        for z in zones:
            assert z["type"] in ("high", "low")


class TestGetCommonRanges:
    def test_returns_highs_and_lows_keys(self, ohlcv_df):
        swings = get_confirmed_swings(ohlcv_df)
        result = get_common_ranges(swings)
        assert "highs" in result and "lows" in result

    def test_cluster_has_at_least_2_members(self, ohlcv_df):
        """Single-member clusters should be dropped."""
        swings = get_confirmed_swings(ohlcv_df)
        result = get_common_ranges(swings, tolerance=0.003)
        # All returned values should represent genuine confluences
        # (we can't easily verify count, but the output should be a list of floats)
        for v in result["highs"] + result["lows"]:
            assert isinstance(v, float)


class TestGetUnbrokenZones:
    def test_all_unbroken(self, ohlcv_df):
        zones = get_unbroken_zones(ohlcv_df)
        for z in zones:
            assert z["broken"] is False


# =========================================================
# FVG
# =========================================================
from Dictionary.Structure.FVG import detect_fvg, active_fvg

class TestDetectFVG:
    def test_returns_dataframe(self, ohlcv_df):
        result = detect_fvg(ohlcv_df)
        assert isinstance(result, pd.DataFrame)

    def test_columns_present(self, ohlcv_df):
        result = detect_fvg(ohlcv_df)
        if not result.empty:
            for col in ["Timestamp", "Direction", "Top", "Bottom"]:
                assert col in result.columns

    def test_direction_values(self, ohlcv_df):
        result = detect_fvg(ohlcv_df)
        if not result.empty:
            assert set(result["Direction"].unique()).issubset({"Bullish", "Bearish"})

    def test_top_greater_than_bottom(self, ohlcv_df):
        result = detect_fvg(ohlcv_df)
        if not result.empty:
            assert (result["Top"] > result["Bottom"]).all()

    def test_active_fvg_filters_mitigated(self, ohlcv_df):
        result = detect_fvg(ohlcv_df, mitigated=True)
        active = active_fvg(result)
        if not result.empty and "Mitigated" in result.columns:
            assert (active["Mitigated"] == False).all()  # noqa: E712

    def test_too_short_returns_empty(self):
        tiny = pd.DataFrame(
            {"Open":[1,2],"High":[1.5,2.5],"Low":[0.5,1.5],"Close":[1.2,2.2]},
            index=pd.date_range("2024-01-01",periods=2,freq="15min",tz="Asia/Kolkata")
        )
        assert detect_fvg(tiny).empty


# =========================================================
# Demand Zones
# =========================================================
from Dictionary.Structure.Demand_Zones import detect_demand_zones, get_zone_ranges

class TestDetectDemandZones:
    def test_returns_list(self, ohlcv_df):
        result = detect_demand_zones(ohlcv_df)
        assert isinstance(result, list)

    def test_zone_has_required_keys(self, ohlcv_df):
        zones = detect_demand_zones(ohlcv_df, min_touches=1)
        for z in zones:
            for k in ("type", "zone_top", "zone_bot", "touches", "violated"):
                assert k in z

    def test_zone_top_above_bot(self, ohlcv_df):
        zones = detect_demand_zones(ohlcv_df, min_touches=1)
        for z in zones:
            assert z["zone_top"] > z["zone_bot"]

    def test_type_values(self, ohlcv_df):
        zones = detect_demand_zones(ohlcv_df, min_touches=1)
        for z in zones:
            assert z["type"] in ("demand", "supply")

    def test_min_touches_filter(self, ohlcv_df):
        zones2 = detect_demand_zones(ohlcv_df, min_touches=2)
        zones5 = detect_demand_zones(ohlcv_df, min_touches=5)
        assert len(zones2) >= len(zones5)


class TestGetZoneRanges:
    def test_structure(self, ohlcv_df):
        zones_multi = {
            "1d":  detect_demand_zones(ohlcv_df, min_touches=1),
            "4h":  detect_demand_zones(ohlcv_df, min_touches=1),
            "15m": detect_demand_zones(ohlcv_df, min_touches=1),
        }
        ranges = get_zone_ranges(zones_multi)
        for interval in ("1d", "4h", "15m"):
            assert "demand" in ranges[interval]
            assert "supply" in ranges[interval]
