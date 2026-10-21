"""
tests/test_confluence.py
========================
Tests for Dimension/confluence.py — HTF signal validation.
No network calls; MARKET_DATA is injected directly.
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock

from Dimension.confluence import validate_signal, validate_batch, _nearest_level


# =========================================================
# _nearest_level (internal helper)
# =========================================================
class TestNearestLevel:
    def test_finds_resistance_within_threshold(self):
        levels = {"highs": [100.0, 200.0], "lows": [80.0]}
        hit = _nearest_level(99.8, levels, threshold=0.005)
        assert hit is not None
        assert hit["level_type"] == "RESISTANCE"
        assert hit["level"] == pytest.approx(100.0)

    def test_finds_support_within_threshold(self):
        levels = {"highs": [120.0], "lows": [80.0, 50.0]}
        hit = _nearest_level(80.2, levels, threshold=0.005)
        assert hit is not None
        assert hit["level_type"] == "SUPPORT"

    def test_returns_none_when_too_far(self):
        levels = {"highs": [200.0], "lows": [50.0]}
        hit = _nearest_level(100.0, levels, threshold=0.003)
        assert hit is None

    def test_returns_closest_level(self):
        levels = {"highs": [100.0, 101.0], "lows": []}
        # 99.5 is 0.5% from 100 and 1.5% from 101 → closest is 100.0
        hit = _nearest_level(99.5, levels, threshold=0.01)
        assert hit["level"] == pytest.approx(100.0)

    def test_empty_levels_returns_none(self):
        assert _nearest_level(100.0, {"highs": [], "lows": []}, 0.01) is None


# =========================================================
# validate_signal
# =========================================================
class TestValidateSignal:
    def _mock_levels(self, highs, lows):
        """Return a mock for _get_levels that always yields given levels."""
        return MagicMock(return_value={"highs": highs, "lows": lows})

    def test_near_resistance_flips_buy_to_sell(self):
        with patch("Dimension.confluence._get_levels",
                   self._mock_levels([100.0], [])):
            result = validate_signal("X.NS", "BUY", 100.1)
        assert result["final_signal"] == "SELL"
        assert result["overridden"] is True
        assert result["action"] == "FADE"

    def test_near_resistance_confirms_sell(self):
        with patch("Dimension.confluence._get_levels",
                   self._mock_levels([100.0], [])):
            result = validate_signal("X.NS", "SELL", 100.1)
        assert result["final_signal"] == "SELL"
        assert result["overridden"] is False
        assert result["action"] == "CONFIRM"

    def test_near_support_flips_sell_to_buy(self):
        with patch("Dimension.confluence._get_levels",
                   self._mock_levels([], [80.0])):
            result = validate_signal("X.NS", "SELL", 79.9)
        assert result["final_signal"] == "BUY"
        assert result["overridden"] is True

    def test_no_nearby_level_follows_raw(self):
        with patch("Dimension.confluence._get_levels",
                   self._mock_levels([200.0], [50.0])):
            result = validate_signal("X.NS", "BUY", 100.0)
        assert result["final_signal"] == "BUY"
        assert result["action"] == "FOLLOW"
        assert result["overridden"] is False

    def test_result_has_required_keys(self):
        with patch("Dimension.confluence._get_levels",
                   self._mock_levels([], [])):
            result = validate_signal("X.NS", "BUY", 100.0)
        for k in ("ticker", "raw_signal", "final_signal", "action",
                  "reason", "overridden"):
            assert k in result

    def test_case_insensitive_signal(self):
        with patch("Dimension.confluence._get_levels",
                   self._mock_levels([], [])):
            r1 = validate_signal("X.NS", "buy", 100.0)
            r2 = validate_signal("X.NS", "BUY", 100.0)
        assert r1["raw_signal"] == r2["raw_signal"]


# =========================================================
# validate_batch
# =========================================================
class TestValidateBatch:
    def test_returns_list_same_length(self):
        signals = [
            {"ticker": "A.NS", "signal": "BUY",  "price": 100.0},
            {"ticker": "B.NS", "signal": "SELL", "price": 200.0},
        ]
        with patch("Dimension.confluence._get_levels",
                   MagicMock(return_value={"highs": [], "lows": []})):
            result = validate_batch(signals)
        assert len(result) == 2

    def test_confluence_key_added(self):
        signals = [{"ticker": "A.NS", "signal": "BUY", "price": 100.0}]
        with patch("Dimension.confluence._get_levels",
                   MagicMock(return_value={"highs": [], "lows": []})):
            result = validate_batch(signals)
        assert "confluence" in result[0]

    def test_incomplete_item_handled(self):
        signals = [{"ticker": "A.NS"}]   # missing signal and price
        result = validate_batch(signals)
        assert result[0]["confluence"] is None
