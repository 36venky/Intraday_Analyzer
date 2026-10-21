"""
tests/test_utils.py
===================
Tests for Dependencies/Utils — Angle, Xval, RollingSignal,
Tax, Percent, Fluctuation (pure logic only).
"""

import pytest
import numpy as np


# =========================================================
# Angle — FIX #10
# =========================================================
from Dependencies.Utils.Angle import get_angle, gat_angle

class TestGetAngle:
    def test_zero_price(self):
        assert get_angle(0) == 0.0

    def test_boundary_5(self):
        assert get_angle(5) == pytest.approx(5.0)

    def test_boundary_1000(self):
        # price exactly at 1000 hits the '>= 1000' guard → 90.0
        assert get_angle(1000) == pytest.approx(90.0)

    def test_just_below_1000(self):
        # 999.9 should interpolate to approximately 85°
        result = get_angle(999.9)
        assert 80.0 < result < 90.0

    def test_over_1000_returns_90(self):
        assert get_angle(1500) == 90.0
        assert get_angle(9999) == 90.0

    def test_midpoint_interpolation(self):
        # Between 5 (→5°) and 10 (→7.5°), midpoint 7.5 → ~6.25°
        result = get_angle(7.5)
        assert 5.0 < result < 7.5

    def test_deprecated_alias(self):
        # gat_angle should give the same result as get_angle
        assert gat_angle(200) == pytest.approx(get_angle(200))

    def test_monotonically_increasing(self):
        prices = [0, 10, 50, 100, 200, 500, 800, 1000, 1500]
        angles = [get_angle(p) for p in prices]
        for a, b in zip(angles, angles[1:]):
            assert b >= a


# =========================================================
# Xval — FIX #9
# =========================================================
from Dependencies.Utils.Xval import Xval

class TestXval:
    def test_all_branches_distinct(self):
        """Every price range now returns a different value."""
        vals = {Xval(50), Xval(100), Xval(400), Xval(1000), Xval(3000)}
        assert len(vals) == 5, "All five ranges should return different values"

    def test_low_price(self):
        assert Xval(30) == 0.3

    def test_mid_price(self):
        assert Xval(150) == 0.4

    def test_high_price(self):
        assert Xval(5000) == 0.8

    def test_boundary_80(self):
        assert Xval(80) == 0.4     # ≥80 → next bracket

    def test_boundary_2000(self):
        assert Xval(2000) == 0.8


# =========================================================
# RollingSignal — FIX #24 (bounded) + FIX #14 (key namespace)
# =========================================================
from Dependencies.Utils.RollingSignal import add_value, reset_history, _MAX_LEN, _history

class TestRollingSignal:
    def setup_method(self):
        reset_history()

    def test_returns_false_with_fewer_than_3_values(self):
        sig, near, md, latest, hist = add_value("strat:TICKER", 0.80)
        assert sig is False

    def test_signal_true_when_threshold_met(self):
        for v in [0.70, 0.72, 0.75]:
            sig, *_ = add_value("strat:TICKER", v)
        assert sig is True

    def test_history_capped_at_max_len(self):
        for i in range(_MAX_LEN + 20):
            add_value("strat:TICKER", float(i) / 100)
        assert len(_history["strat:TICKER"]) <= _MAX_LEN

    def test_separate_keys_do_not_interfere(self):
        add_value("s1:A", 0.9)
        add_value("s2:A", 0.1)
        assert list(_history["s1:A"])[-1] == pytest.approx(0.9)
        assert list(_history["s2:A"])[-1] == pytest.approx(0.1)

    def test_reset_single_key(self):
        add_value("s:X", 0.5)
        reset_history("s:X")
        assert "s:X" not in _history

    def test_reset_all(self):
        add_value("s:X", 0.5)
        add_value("s:Y", 0.6)
        reset_history()
        assert len(_history) == 0


# =========================================================
# Tax — Groww charge calculator
# =========================================================
from Dependencies.Features.Tax import calculate_groww_intraday

class TestTax:
    def test_long_profit(self):
        r = calculate_groww_intraday(100, 110, 10, "LONG")
        assert r["Gross Profit"] == pytest.approx(100.0)
        assert r["Net Profit"] < r["Gross Profit"]
        assert r["Total Charges"] > 0

    def test_long_loss(self):
        r = calculate_groww_intraday(110, 100, 10, "LONG")
        assert r["Gross Profit"] == pytest.approx(-100.0)
        assert r["Net Profit"] < r["Gross Profit"]

    def test_short_profit(self):
        r = calculate_groww_intraday(110, 100, 10, "SHORT")
        assert r["Gross Profit"] == pytest.approx(100.0)

    def test_invalid_position_raises(self):
        with pytest.raises(ValueError):
            calculate_groww_intraday(100, 110, 10, "HOLD")

    def test_charges_non_negative(self):
        r = calculate_groww_intraday(100, 105, 1, "LONG")
        assert r["Total Charges"] >= 0


# =========================================================
# Percent / CandleBreakdown
# =========================================================
from Dependencies.Utils.Percent import candle_breakdown

class TestCandleBreakdown:
    def test_bullish_body(self):
        bd = candle_breakdown(100, 110, 98, 108)
        assert bd.label == "Bullish"
        # rounding means sum may differ by up to 0.1
        assert bd.body_pct + bd.upper_wick_pct + bd.lower_wick_pct == pytest.approx(100.0, abs=0.1)

    def test_bearish_body(self):
        bd = candle_breakdown(108, 110, 98, 100)
        assert bd.label == "Bearish"

    def test_doji(self):
        bd = candle_breakdown(100, 105, 95, 100.1)
        assert bd.label == "Doji"

    def test_flat_candle(self):
        bd = candle_breakdown(100, 100, 100, 100)
        assert bd.body_pct == 0.0
        assert bd.label == "Doji"

    def test_percentages_sum_to_100(self):
        for o, h, l, c in [(100, 115, 90, 110), (200, 210, 195, 198)]:
            bd = candle_breakdown(o, h, l, c)
            total = bd.body_pct + bd.upper_wick_pct + bd.lower_wick_pct
            assert total == pytest.approx(100.0, abs=0.1)
