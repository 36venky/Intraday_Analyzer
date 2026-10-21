"""
tests/test_database.py
======================
Tests for Dependencies/Features/Database.py (SQLite rewrite — FIX #6 / #23).
Uses a temporary DB path so tests never touch the real Data_Sets/signals.db.
"""

import os
import sqlite3
import pytest
from unittest.mock import patch


# ── patch the DB path before importing the module ──────────────────────
@pytest.fixture(autouse=True)
def _patch_db(tmp_path):
    test_db = str(tmp_path / "signals_test.db")
    with patch("Dependencies.Features.Database._DB_PATH", test_db), \
         patch("Dependencies.Features.Database._conn", None):
        # Also reset the module-level connection so each test gets a fresh one
        import Dependencies.Features.Database as db_mod
        db_mod._conn = None
        yield test_db
        # Teardown: close connection
        if db_mod._conn is not None:
            try:
                db_mod._conn.close()
            except Exception:
                pass
            db_mod._conn = None


import Dependencies.Features.Database as db


class TestStoreSignal:
    def test_insert_during_market_hours(self):
        with patch("Dependencies.Features.Database._is_market_hours", return_value=True):
            db.store_signal("test_strat", "IRCTC.NS", "BUY", r2=0.91)
        rows = db.get_signals("test_strat")
        assert len(rows) == 1
        assert rows[0]["ticker"] == "IRCTC.NS"
        assert rows[0]["signal"] == "BUY"

    def test_skipped_outside_market_hours(self):
        with patch("Dependencies.Features.Database._is_market_hours", return_value=False):
            db.store_signal("test_strat", "IRCTC.NS", "BUY")
        rows = db.get_signals("test_strat")
        assert len(rows) == 0

    def test_kwargs_stored_as_json_meta(self):
        with patch("Dependencies.Features.Database._is_market_hours", return_value=True):
            db.store_signal("test_strat", "TCS.NS", "SELL", r2=0.87, price=3500.0)
        rows = db.get_signals("test_strat", ticker="TCS.NS")
        assert len(rows) == 1
        meta = rows[0]["meta"]
        assert isinstance(meta, dict)
        assert meta["r2"] == pytest.approx(0.87)
        assert meta["price"] == pytest.approx(3500.0)

    def test_multiple_signals_stored(self):
        with patch("Dependencies.Features.Database._is_market_hours", return_value=True):
            for i in range(5):
                db.store_signal("test_strat", f"T{i}.NS", "BUY")
        rows = db.get_signals("test_strat", limit=10)
        assert len(rows) == 5


class TestGetSignals:
    def test_returns_list(self):
        rows = db.get_signals("nonexistent_strategy")
        assert isinstance(rows, list)

    def test_ticker_filter(self):
        with patch("Dependencies.Features.Database._is_market_hours", return_value=True):
            db.store_signal("strat", "RELIANCE.NS", "BUY")
            db.store_signal("strat", "TCS.NS", "SELL")
        rows = db.get_signals("strat", ticker="RELIANCE.NS")
        assert all(r["ticker"] == "RELIANCE.NS" for r in rows)

    def test_limit_respected(self):
        with patch("Dependencies.Features.Database._is_market_hours", return_value=True):
            for i in range(20):
                db.store_signal("strat2", "X.NS", "BUY")
        rows = db.get_signals("strat2", limit=5)
        assert len(rows) <= 5

    def test_most_recent_first(self):
        with patch("Dependencies.Features.Database._is_market_hours", return_value=True):
            db.store_signal("strat3", "A.NS", "BUY")
            db.store_signal("strat3", "B.NS", "SELL")
        rows = db.get_signals("strat3", limit=10)
        # id DESC → highest id first
        ids = [r["id"] for r in rows]
        assert ids == sorted(ids, reverse=True)


class TestClearSignals:
    def test_clear_removes_all_rows(self):
        with patch("Dependencies.Features.Database._is_market_hours", return_value=True):
            db.store_signal("clear_strat", "X.NS", "BUY")
            db.store_signal("clear_strat", "Y.NS", "SELL")
        db.clear_signals("clear_strat")
        assert db.get_signals("clear_strat") == []

    def test_clear_empty_table_is_safe(self):
        db.clear_signals("empty_strat")   # should not raise


class TestWALMode:
    def test_wal_mode_enabled(self, tmp_path):
        """Verify WAL journal mode is set on the DB file."""
        import Dependencies.Features.Database as db_mod
        # Force a fresh connection
        db_mod._conn = None
        conn = db_mod._get_conn()
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert mode == "wal"
