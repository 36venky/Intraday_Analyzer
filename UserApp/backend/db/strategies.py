"""
UserApp/backend/db/strategies.py
==================================
Multi-tenant strategy store.

This is a SEPARATE database from the legacy StrategyEngine/database.py.
Adds  user_id  so each user only sees and manages their own strategies.

Schema
------
  id               INTEGER  PRIMARY KEY AUTOINCREMENT
  user_id          INTEGER  NOT NULL  (FK → users.id)
  name             TEXT     NOT NULL
  raw_text         TEXT     NOT NULL
  strategy_json    TEXT     NOT NULL  (JSON blob from parse_strategy())
  stock_group      TEXT     DEFAULT 'ALL'
  active           INTEGER  DEFAULT 1
  alert_whatsapp   INTEGER  DEFAULT 1
  created_at       TEXT     NOT NULL
  last_triggered   TEXT
"""

import os
import json
import sqlite3
import threading
import logging
import datetime as _dt
from typing import Optional

_HERE    = os.path.dirname(os.path.abspath(__file__))
_DB_PATH = os.path.join(_HERE, "..", "data", "strategies.db")

_lock = threading.Lock()
_conn: Optional[sqlite3.Connection] = None

_DDL = """
CREATE TABLE IF NOT EXISTS strategies (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL,
    name             TEXT    NOT NULL,
    raw_text         TEXT    NOT NULL,
    strategy_json    TEXT    NOT NULL,
    stock_group      TEXT    DEFAULT 'ALL',
    active           INTEGER DEFAULT 1,
    alert_whatsapp   INTEGER DEFAULT 1,
    created_at       TEXT    NOT NULL,
    last_triggered   TEXT
);
CREATE INDEX IF NOT EXISTS idx_strategies_user ON strategies (user_id);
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
                # Execute each statement separately (CREATE INDEX needs separate exec)
                for stmt in _DDL.strip().split(";"):
                    s = stmt.strip()
                    if s:
                        _conn.execute(s)
                _conn.commit()
    return _conn


def _row_to_dict(row) -> dict:
    d = dict(row)
    try:
        d["strategy_json"] = json.loads(d["strategy_json"])
    except Exception:
        pass
    return d


# ── CRUD ─────────────────────────────────────────────────

def save_strategy(
    user_id        : int,
    name           : str,
    raw_text       : str,
    strategy_json  : dict,
    stock_group    : str  = "ALL",
    alert_whatsapp : bool = True,
) -> int:
    conn = _get_conn()
    with _lock:
        cur = conn.execute(
            """INSERT INTO strategies
               (user_id, name, raw_text, strategy_json, stock_group, active, alert_whatsapp, created_at)
               VALUES (?,?,?,?,?,1,?,?)""",
            (
                user_id,
                name,
                raw_text,
                json.dumps(strategy_json),
                stock_group,
                1 if alert_whatsapp else 0,
                _dt.datetime.now(_dt.timezone.utc).isoformat(),
            ),
        )
        conn.commit()
    logging.info(f"[StratDB] user={user_id} saved strategy '{name}' id={cur.lastrowid}")
    return cur.lastrowid


def list_strategies(user_id: int) -> list[dict]:
    """Return all strategies (active + inactive) for a user."""
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM strategies WHERE user_id=? ORDER BY id DESC",
        (user_id,),
    ).fetchall()
    conn.row_factory = None
    return [_row_to_dict(r) for r in rows]


def get_strategy(strategy_id: int, user_id: int) -> Optional[dict]:
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT * FROM strategies WHERE id=? AND user_id=?",
        (strategy_id, user_id),
    ).fetchone()
    conn.row_factory = None
    return _row_to_dict(row) if row else None


def toggle_strategy(strategy_id: int, user_id: int, active: bool) -> None:
    conn = _get_conn()
    with _lock:
        conn.execute(
            "UPDATE strategies SET active=? WHERE id=? AND user_id=?",
            (1 if active else 0, strategy_id, user_id),
        )
        conn.commit()


def delete_strategy(strategy_id: int, user_id: int) -> None:
    conn = _get_conn()
    with _lock:
        conn.execute(
            "DELETE FROM strategies WHERE id=? AND user_id=?",
            (strategy_id, user_id),
        )
        conn.commit()


def update_last_triggered(strategy_id: int) -> None:
    conn = _get_conn()
    with _lock:
        conn.execute(
            "UPDATE strategies SET last_triggered=? WHERE id=?",
            (_dt.datetime.now(_dt.timezone.utc).isoformat(), strategy_id),
        )
        conn.commit()


def load_all_active() -> list[dict]:
    """
    Used by the runner — returns ALL active strategies across ALL users.
    Each dict includes user_id so the runner can look up the WhatsApp number.
    """
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM strategies WHERE active=1 ORDER BY id",
    ).fetchall()
    conn.row_factory = None
    return [_row_to_dict(r) for r in rows]
