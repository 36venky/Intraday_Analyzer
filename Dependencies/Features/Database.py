"""
Features/Database.py
====================
FIX #6  — Single long-lived SQLite connection with WAL mode; no
           open/close per signal.
FIX #23 — Signals stored in SQLite instead of flat text files, giving
           atomic writes, concurrent read safety, and queryable history.

All signal writes go through store_signal().
All reads go through get_signals().
The MongoDB dependency (pymongo) is removed; .env no longer needs MONGO_URI
for this module.

Schema
------
Each strategy gets its own table:

    CREATE TABLE "<strategy>" (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT    NOT NULL,
        ticker    TEXT    NOT NULL,
        signal    TEXT,
        ...extra kwargs stored as JSON in 'meta' column...
    )
"""

import os
import json
import logging
import sqlite3
import threading
from datetime import datetime, time as dtime
from typing import Any

# =========================================================
# CONFIG
# =========================================================

_HERE         = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
_DB_PATH      = os.path.join(_PROJECT_ROOT, "Data_Sets", "signals.db")

_MARKET_OPEN  = dtime(9, 15)
_MARKET_CLOSE = dtime(15, 15)

# Module-level connection + lock (one per process)
_conn_lock = threading.Lock()
_conn: sqlite3.Connection | None = None


# =========================================================
# CONNECTION MANAGEMENT
# =========================================================

def _get_conn() -> sqlite3.Connection:
    """
    Return the module-level connection, creating it on first call.
    WAL mode allows concurrent readers + one writer safely.
    """
    global _conn
    if _conn is None:
        with _conn_lock:
            if _conn is None:          # double-checked locking
                os.makedirs(os.path.dirname(_DB_PATH), exist_ok=True)
                _conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
                _conn.execute("PRAGMA journal_mode=WAL")
                _conn.execute("PRAGMA synchronous=NORMAL")
                _conn.commit()
    return _conn


def _ensure_table(strategy: str) -> None:
    conn = _get_conn()
    with _conn_lock:
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS "{strategy}" (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT    NOT NULL,
                ticker    TEXT    NOT NULL,
                signal    TEXT,
                meta      TEXT
            )
        """)
        conn.execute(
            f'CREATE INDEX IF NOT EXISTS "idx_{strategy}_ticker" '
            f'ON "{strategy}" (ticker)'
        )
        conn.commit()


# =========================================================
# MARKET HOURS GUARD
# =========================================================

def _is_market_hours() -> bool:
    now = datetime.now()
    return now.weekday() <= 4 and _MARKET_OPEN <= now.time() <= _MARKET_CLOSE


# =========================================================
# PUBLIC API
# =========================================================

def store_signal(strategy: str, ticker: str, signal: str, **kwargs: Any) -> None:
    """
    Persist a signal to the SQLite signals DB.

    Parameters
    ----------
    strategy : table name, e.g. "regression"
    ticker   : stock symbol, e.g. "IRCTC.NS"
    signal   : "BUY" | "SELL" | any label
    **kwargs : extra metadata stored as JSON in the 'meta' column
    """
    if not _is_market_hours():
        logging.debug(f"[{strategy}] Signal skipped — outside market hours.")
        return

    _ensure_table(strategy)
    meta = json.dumps(kwargs) if kwargs else None

    with _conn_lock:
        try:
            _get_conn().execute(
                f'INSERT INTO "{strategy}" (timestamp, ticker, signal, meta) '
                f'VALUES (?, ?, ?, ?)',
                (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ticker, signal, meta),
            )
            _get_conn().commit()
            logging.info(f"[{strategy}] ✅ {signal} stored for {ticker}.")
        except sqlite3.Error as e:
            logging.error(f"[{strategy}] ❌ DB insert failed for {ticker}: {e}")


def get_signals(strategy: str, ticker: str = None, limit: int = 50) -> list[dict]:
    """
    Fetch recent signals from a strategy table.

    Parameters
    ----------
    strategy : table name
    ticker   : optional filter; None returns all tickers
    limit    : max rows returned (most recent first)

    Returns
    -------
    list of dicts with keys: id, timestamp, ticker, signal, meta (parsed)
    """
    _ensure_table(strategy)
    where = "WHERE ticker = ?" if ticker else ""
    args  = (ticker,) if ticker else ()
    sql   = (
        f'SELECT id, timestamp, ticker, signal, meta '
        f'FROM "{strategy}" {where} '
        f'ORDER BY id DESC LIMIT {limit}'
    )
    try:
        conn = _get_conn()
        conn.row_factory = sqlite3.Row
        rows = conn.execute(sql, args).fetchall()
        conn.row_factory = None
        result = []
        for r in rows:
            row_dict = dict(r)
            if row_dict.get("meta"):
                try:
                    row_dict["meta"] = json.loads(row_dict["meta"])
                except (json.JSONDecodeError, TypeError):
                    pass
            result.append(row_dict)
        return result
    except sqlite3.Error as e:
        logging.error(f"[{strategy}] ❌ DB fetch failed: {e}")
        return []


def clear_signals(strategy: str) -> None:
    """Delete all documents in a strategy table."""
    _ensure_table(strategy)
    with _conn_lock:
        try:
            cur = _get_conn().execute(f'DELETE FROM "{strategy}"')
            _get_conn().commit()
            logging.info(f"[{strategy}] ✅ Cleared {cur.rowcount} signals.")
        except sqlite3.Error as e:
            logging.error(f"[{strategy}] ❌ DB clear failed: {e}")


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    print("Storing test signals...")
    store_signal("fluctuation", "IRCTC.NS",   "BUY",  r2=0.91, price=845.5)
    store_signal("fluctuation", "CGPOWER.NS", "SELL", r2=0.87, price=312.0)
    store_signal("smooth",      "IRCTC.NS",   "BUY",  distance=0.021)

    print("\nFetching fluctuation signals:")
    for s in get_signals("fluctuation"):
        print(s)

    print("\nFetching smooth signals for IRCTC.NS:")
    for s in get_signals("smooth", ticker="IRCTC.NS"):
        print(s)
