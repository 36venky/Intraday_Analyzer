"""
tests/test_performance.py
=========================
Tests for Dimension/performance.py — FIX #11 (reads SQLite, not flat files).
"""

import pytest
import sqlite3
import os
from unittest.mock import patch
from Dimension.performance import (
    _compute_metrics,
    _empty_matrix,
    _max_drawdown,
    calculate_performance,
    print_report,
)


# =========================================================
# _max_drawdown
# =========================================================
class TestMaxDrawdown:
    def test_all_wins_no_drawdown(self):
        assert _max_drawdown([10, 20, 30]) == 0.0

    def test_single_loss(self):
        assert _max_drawdown([-50]) == pytest.approx(-50.0)

    def test_wins_then_loss(self):
        dd = _max_drawdown([100, 100, -50])
        assert dd == pytest.approx(-50.0)

    def test_empty_returns_zero(self):
        assert _max_drawdown([]) == 0.0

    def test_peak_trough(self):
        # equity: 10 → 20 → 5 → 30 → 10
        # peak=20, trough after=5  → dd=-15
        dd = _max_drawdown([10, 10, -15, 25, -20])
        assert dd <= -15.0


# =========================================================
# _compute_metrics
# =========================================================
class TestComputeMetrics:
    def _make_trades(self):
        return [
            {"ticker": "A", "position": "LONG",
             "entry": 100.0, "exit": 110.0, "entry_t": "", "exit_t": ""},
            {"ticker": "B", "position": "LONG",
             "entry": 200.0, "exit": 190.0, "entry_t": "", "exit_t": ""},
            {"ticker": "C", "position": "SHORT",
             "entry": 300.0, "exit": 290.0, "entry_t": "", "exit_t": ""},
        ]

    def test_trade_count(self):
        m = _compute_metrics(self._make_trades(), qty=1, capital=50_000)
        assert m["total_trades"] == 3

    def test_wins_and_losses(self):
        m = _compute_metrics(self._make_trades(), qty=1, capital=50_000)
        assert m["wins"] + m["losses"] == 3

    def test_accuracy_range(self):
        m = _compute_metrics(self._make_trades(), qty=1, capital=50_000)
        assert 0.0 <= m["accuracy_pct"] <= 100.0

    def test_net_pnl_less_than_gross(self):
        m = _compute_metrics(self._make_trades(), qty=1, capital=50_000)
        assert m["net_pnl"] <= m["gross_pnl"]

    def test_empty_trades_returns_empty_matrix(self):
        m = _compute_metrics([], qty=1, capital=50_000)
        assert m["total_trades"] == 0
        assert m["net_pnl"] == 0.0

    def test_roi_is_net_over_capital(self):
        m = _compute_metrics(self._make_trades(), qty=1, capital=50_000)
        expected_roi = round(m["net_pnl"] / 50_000 * 100, 2)
        assert m["roi_pct"] == pytest.approx(expected_roi)


# =========================================================
# _empty_matrix
# =========================================================
class TestEmptyMatrix:
    def test_all_zeros(self):
        m = _empty_matrix()
        assert m["total_trades"] == 0
        assert m["net_pnl"] == 0.0
        assert m["trades"] == []


# =========================================================
# calculate_performance — with mocked SQLite
# =========================================================
class TestCalculatePerformance:
    def test_returns_dict(self, tmp_path):
        snap_db = str(tmp_path / "snapshots.db")
        sig_db  = str(tmp_path / "signals.db")
        with patch("Dimension.performance._SNAPSHOT_DB", snap_db), \
             patch("Dimension.performance._SIGNALS_DB", sig_db), \
             patch("Dimension.performance._SIGNALS_DIR", str(tmp_path)):
            m = calculate_performance("regression", qty=1, capital=18_000)
        assert isinstance(m, dict)
        assert "total_trades" in m

    def test_missing_db_returns_empty_matrix(self, tmp_path):
        with patch("Dimension.performance._SNAPSHOT_DB",
                   str(tmp_path / "missing.db")), \
             patch("Dimension.performance._SIGNALS_DB",
                   str(tmp_path / "missing2.db")), \
             patch("Dimension.performance._SIGNALS_DIR", str(tmp_path)):
            m = calculate_performance("regression")
        assert m["total_trades"] == 0


# =========================================================
# print_report smoke test
# =========================================================
class TestPrintReport:
    def test_does_not_raise(self, capsys):
        print_report(_empty_matrix(), title="test")
        captured = capsys.readouterr()
        assert "TEST" in captured.out
