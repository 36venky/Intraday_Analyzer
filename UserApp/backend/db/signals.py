"""
UserApp/backend/db/signals.py
==============================
Read-only facade over the existing Data_Sets/signals.db
plus a user-facing signals store keyed by user_id.

The backend's signals DB stores fired signal history per user
so the dashboard can show "what alerts were sent to me".
"""

import os
import json
import sqlite3
import threading
import datetime as _dt
from typing import Optional

_HERE    = os.path.dirname(os.path.abspath(__file__))
_DB_PATH = os.path.join(_HERE, "..", "data", "user_signals.db")

_lock = threading.Lock()
_conn: Optional[sqlite3.Connection] = None

_DDL = """
CREATE TABLE IF NOT EXISTS user_signals (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL,
    strategy_id   INTEGER NOT NULL,
    strategy_name TEXT,
    ticker        TEXT    NOT NULL,
    signal        TEXT    NOT NULL,
    reason        TEXT,
    fired_at      TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_usig_user ON user_signals (user_id);
"""


def _get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        with _lock:
            if _conn is None:
                os.makedirs(os.path.dirname(_DB_PATH), exist_ok=True)
                _conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
                _conn.execute("PRAGMA journal_mode=WAL")
                _conn.execute("PRAGMA synchronous=NORMAL")
                for stmt in _DDL.strip().split(";"):
                    s = stmt.strip()
                    if s:
                        _conn.execute(s)
                _conn.commit()
    return _conn


def record_signal(
    user_id      : int,
    strategy_id  : int,
    strategy_name: str,
    ticker       : str,
    signal       : str,
    reason       : str = "",
) -> None:
    conn = _get_conn()
    with _lock:
        conn.execute(
            """INSERT INTO user_signals
               (user_id, strategy_id, strategy_name, ticker, signal, reason, fired_at)
               VALUES (?,?,?,?,?,?,?)""",
            (user_id, strategy_id, strategy_name, ticker, signal, reason,
             _dt.datetime.now(_dt.timezone.utc).isoformat()),
        )
        conn.commit()


def get_signals(
    user_id : int,
    limit   : int = 50,
    offset  : int = 0,
) -> list[dict]:
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """SELECT * FROM user_signals WHERE user_id=?
           ORDER BY id DESC LIMIT ? OFFSET ?""",
        (user_id, limit, offset),
    ).fetchall()
    conn.row_factory = None
    return [dict(r) for r in rows]


def count_signals(user_id: int) -> int:
    conn = _get_conn()
    row = conn.execute(
        "SELECT COUNT(*) FROM user_signals WHERE user_id=?", (user_id,)
    ).fetchone()
    return row[0] if row else 0
