"""
tests/test_demand_zones.py
==========================
Tests for Dictionary/Structure/Demand_Zones.py.
Focused on zone detection logic, deduplication, and range summary.
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch

from Dictionary.Structure.Demand_Zones import (
    detect_demand_zones,
    _deduplicate_zones,
    get_zone_ranges,
    get_demand_zones_multi,
)


# ── helpers ────────────────────────────────────────────────────────────

def _make_impulse_df() -> pd.DataFrame:
    """
    Synthetic OHLCV with a clear base + impulse pattern so
    detect_demand_zones reliably finds at least one demand zone.

    Layout:
    - bars  0-4 : price far above zone  (H=115, L=112 — never inside)
    - bars  5-7 : tight consolidation base  (zone will be ~108.5–110.8)
    - bar   8   : strong bullish impulse (close=120, body=10 >> 1.6×avg_base)
    - bars  9-13: price far above zone  (H=125, L=122 — outside, so last_exit stops)
    - bar  14   : FIRST revisit — dips into zone  (L=109.0)
    - bars 15-19: price far above zone again  (H=125, L=122)
    - bar  20   : SECOND revisit — dips into zone  (L=109.0)
    - bars 21-29: price above zone
    """
    n = 30
    # default: price well above zone
    opens  = np.full(n, 123.0)
    closes = np.full(n, 124.0)
    highs  = np.full(n, 125.0)
    lows   = np.full(n, 122.0)

    # base bars 5–7: small body, range 2.3  → body/range = 0.3/2.3 ≈ 0.13 < 0.45
    for i in range(5, 8):
        opens[i]  = 110.0
        closes[i] = 110.3   # body = 0.3
        highs[i]  = 110.8   # range = 2.3
        lows[i]   = 108.5

    # bar 8: impulse  — body = 10,  avg_base = 0.3  →  10 >> 1.6×0.3=0.48
    opens[8]  = 110.0
    closes[8] = 120.0
    highs[8]  = 120.5
    lows[8]   = 109.8

    # bar 14: FIRST revisit into zone [108.5–110.8]
    opens[14]  = 111.0
    closes[14] = 110.5   # close stays inside zone (no violation: 110.5 > 108.5*(1-0.003))
    highs[14]  = 112.0
    lows[14]   = 109.0   # enters zone

    # bar 20: SECOND revisit — bars 15-19 have lows=122 (outside), so last_exit=14 → k=20 > 15
    opens[20]  = 111.0
    closes[20] = 110.5
    highs[20]  = 112.0
    lows[20]   = 109.0   # enters zone again

    idx = pd.date_range("2024-01-02 09:15", periods=n, freq="15min",
                        tz="Asia/Kolkata")
    return pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows,
         "Close": closes, "Volume": np.ones(n) * 10_000},
        index=idx,
    )


# =========================================================
# detect_demand_zones
# =========================================================
class TestDetectDemandZones:
    def test_returns_list(self, ohlcv_df):
        assert isinstance(detect_demand_zones(ohlcv_df), list)

    def test_zone_keys_present(self, ohlcv_df):
        zones = detect_demand_zones(ohlcv_df, min_touches=1)
        for z in zones:
            for k in ("type", "zone_top", "zone_bot",
                      "left", "touches", "violated", "fresh"):
                assert k in z, f"Missing key: {k}"

    def test_type_values_valid(self, ohlcv_df):
        for z in detect_demand_zones(ohlcv_df, min_touches=1):
            assert z["type"] in ("demand", "supply")

    def test_top_above_bot(self, ohlcv_df):
        for z in detect_demand_zones(ohlcv_df, min_touches=1):
            assert z["zone_top"] > z["zone_bot"]

    def test_touches_gte_min(self, ohlcv_df):
        for mt in (1, 2, 3):
            for z in detect_demand_zones(ohlcv_df, min_touches=mt):
                assert z["touches"] >= mt

    def test_impulse_df_finds_demand_zone(self):
        df    = _make_impulse_df()
        zones = detect_demand_zones(df, min_touches=2,
                                    impulse_ratio=1.2, base_body_max=0.5)
        demand_zones = [z for z in zones if z["type"] == "demand"]
        assert len(demand_zones) >= 1, \
            "Expected at least one demand zone in impulse test data"
    def test_zone_type_filter_demand_only(self, ohlcv_df):
        zones = detect_demand_zones(ohlcv_df, zone_type="demand", min_touches=1)
        for z in zones:
            assert z["type"] == "demand"

    def test_zone_type_filter_supply_only(self, ohlcv_df):
        zones = detect_demand_zones(ohlcv_df, zone_type="supply", min_touches=1)
        for z in zones:
            assert z["type"] == "supply"

    def test_more_touches_fewer_zones(self, ohlcv_df):
        z2 = detect_demand_zones(ohlcv_df, min_touches=2)
        z4 = detect_demand_zones(ohlcv_df, min_touches=4)
        assert len(z2) >= len(z4)

    def test_short_df_returns_empty(self, short_ohlcv_df):
        zones = detect_demand_zones(short_ohlcv_df)
        assert isinstance(zones, list)   # may be empty, but should not raise

    def test_empty_df_returns_empty(self):
        empty = pd.DataFrame(
            columns=["Open", "High", "Low", "Close", "Volume"]
        )
        assert detect_demand_zones(empty) == []

    def test_fresh_flag_consistent_with_violated(self, ohlcv_df):
        for z in detect_demand_zones(ohlcv_df, min_touches=1):
            assert z["fresh"] == (not z["violated"])


# =========================================================
# _deduplicate_zones
# =========================================================
class TestDeduplicateZones:
    def _zone(self, bot, top, touches, ztype="demand"):
        return {
            "type": ztype, "zone_top": top, "zone_bot": bot,
            "left": 0, "touches": touches, "violated": False, "fresh": True,
        }

    def test_empty_returns_empty(self):
        assert _deduplicate_zones([]) == []

    def test_non_overlapping_kept(self):
        zones = [self._zone(100, 105, 2), self._zone(200, 205, 2)]
        result = _deduplicate_zones(zones)
        assert len(result) == 2

    def test_overlapping_keeps_higher_touch(self):
        z1 = self._zone(100, 105, 2)
        z2 = self._zone(101, 106, 5)   # overlaps z1, higher touches
        result = _deduplicate_zones([z1, z2])
        assert len(result) == 1
        assert result[0]["touches"] == 5

    def test_overlapping_equal_touches_keeps_newer(self):
        z1 = {**self._zone(100, 105, 3), "left": 10}
        z2 = {**self._zone(101, 106, 3), "left": 20}   # newer
        result = _deduplicate_zones([z1, z2])
        assert len(result) == 1
        assert result[0]["left"] == 20

    def test_different_types_not_merged(self):
        z1 = self._zone(100, 105, 3, "demand")
        z2 = self._zone(101, 106, 3, "supply")
        result = _deduplicate_zones([z1, z2])
        assert len(result) == 2


# =========================================================
# get_zone_ranges
# =========================================================
class TestGetZoneRanges:
    def test_structure_has_all_intervals(self):
        zones_multi = {
            "1d":  [{"type": "demand", "zone_top": 110, "zone_bot": 100,
                     "touches": 2, "violated": False, "fresh": True}],
            "4h":  [],
            "15m": [{"type": "supply", "zone_top": 120, "zone_bot": 115,
                     "touches": 3, "violated": False, "fresh": True}],
        }
        result = get_zone_ranges(zones_multi)
        for interval in ("1d", "4h", "15m"):
            assert "demand" in result[interval]
            assert "supply" in result[interval]

    def test_active_only_excludes_violated(self):
        zones_multi = {
            "15m": [
                {"type": "demand", "zone_top": 110, "zone_bot": 100,
                 "touches": 2, "violated": True,  "fresh": False},
                {"type": "demand", "zone_top": 120, "zone_bot": 115,
                 "touches": 2, "violated": False, "fresh": True},
            ]
        }
        result = get_zone_ranges(zones_multi, active_only=True)
        assert len(result["15m"]["demand"]) == 1
        assert result["15m"]["demand"][0]["top"] == 120

    def test_active_only_false_includes_violated(self):
        zones_multi = {
            "15m": [
                {"type": "demand", "zone_top": 110, "zone_bot": 100,
                 "touches": 2, "violated": True, "fresh": False},
            ]
        }
        result = get_zone_ranges(zones_multi, active_only=False)
        assert len(result["15m"]["demand"]) == 1

    def test_range_entry_keys(self):
        zones_multi = {
            "15m": [{"type": "supply", "zone_top": 200, "zone_bot": 195,
                     "touches": 4, "violated": False, "fresh": True}]
        }
        result = get_zone_ranges(zones_multi)
        entry = result["15m"]["supply"][0]
        assert "top"     in entry
        assert "bot"     in entry
        assert "touches" in entry


# =========================================================
# get_demand_zones_multi — with mocked get_data
# =========================================================
class TestGetDemandZonesMulti:
    def test_returns_all_three_intervals(self, ohlcv_df):
        with patch("Dictionary.Structure.Demand_Zones.get_data",
                   return_value=ohlcv_df):
            result = get_demand_zones_multi("TEST.NS")
        assert set(result.keys()) == {"1d", "4h", "15m"}

    def test_no_data_gives_empty_list(self):
        with patch("Dictionary.Structure.Demand_Zones.get_data",
                   return_value=None):
            result = get_demand_zones_multi("TEST.NS")
        for interval in ("1d", "4h", "15m"):
            assert result[interval] == []

    def test_zone_type_param_forwarded(self, ohlcv_df):
        with patch("Dictionary.Structure.Demand_Zones.get_data",
                   return_value=ohlcv_df):
            result = get_demand_zones_multi("TEST.NS", zone_type="demand",
                                            min_touches=1)
        for zones in result.values():
            for z in zones:
                assert z["type"] == "demand"
