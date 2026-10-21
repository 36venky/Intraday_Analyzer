"""
StrategyEngine/database.py
===========================
SQLite CRUD for user-defined strategies.

Table: user_strategies
Each row stores one strategy as a JSON blob alongside display metadata.

Schema
------
  id             INTEGER  PRIMARY KEY AUTOINCREMENT
  name           TEXT     NOT NULL
  raw_text       TEXT     NOT NULL      -- original plain-English input
  strategy_json  TEXT     NOT NULL      -- JSON output from parse_strategy()
  stock_group    TEXT     DEFAULT 'ALL' -- ticker group to scan
  active         INTEGER  DEFAULT 1     -- 1=active, 0=paused
  alert_whatsapp INTEGER  DEFAULT 1     -- 1=send WhatsApp alert
  created_at     TEXT     NOT NULL
  last_triggered TEXT                   -- last time the strategy fired
"""

import os
import json
import sqlite3
import logging
import threading
from datetime import datetime
from typing import Optional

# =========================================================
# CONFIG
# =========================================================

_HERE    = os.path.dirname(os.path.abspath(__file__))
_DB_PATH = os.path.abspath(
    os.path.join(_HERE, "..", "Data_Sets", "user_strategies.db")
)

_conn_lock = threading.Lock()
_conn: Optional[sqlite3.Connection] = None

_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS user_strategies (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT    NOT NULL,
    raw_text       TEXT    NOT NULL,
    strategy_json  TEXT    NOT NULL,
    stock_group    TEXT    DEFAULT 'ALL',
    active         INTEGER DEFAULT 1,
    alert_whatsapp INTEGER DEFAULT 1,
    created_at     TEXT    NOT NULL,
    last_triggered TEXT
);
"""


# =========================================================
# CONNECTION
# =========================================================

def _get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        with _conn_lock:
            if _conn is None:
                os.makedirs(os.path.dirname(_DB_PATH), exist_ok=True)
                _conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
                _conn.execute("PRAGMA journal_mode=WAL")
                _conn.execute("PRAGMA synchronous=NORMAL")
                _conn.execute(_CREATE_SQL)
                _conn.commit()
                logging.info(f"[StrategyDB] Connected to {_DB_PATH}")
    return _conn


# =========================================================
# PUBLIC API
# =========================================================

def save_strategy(
    name           : str,
    raw_text       : str,
    strategy_json  : dict,
    stock_group    : str  = "ALL",
    alert_whatsapp : bool = True,
) -> int:
    """
    Insert a new user strategy into the DB.

    Parameters
    ----------
    name           : display name
    raw_text       : original plain-English input from the user
    strategy_json  : parsed strategy dict from parse_strategy()
    stock_group    : ticker group to scan ("ALL", "NIFTY50", etc.)
    alert_whatsapp : whether to send a WhatsApp alert when fired

    Returns
    -------
    The new row's id (int).
    """
    conn = _get_conn()
    with _conn_lock:
        cur = conn.execute(
            """INSERT INTO user_strategies
               (name, raw_text, strategy_json, stock_group, active, alert_whatsapp, created_at)
               VALUES (?, ?, ?, ?, 1, ?, ?)""",
            (
                name,
                raw_text,
                json.dumps(strategy_json),
                stock_group,
                1 if alert_whatsapp else 0,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            )
        )
        conn.commit()
        logging.info(f"[StrategyDB] Saved strategy '{name}' (id={cur.lastrowid}).")
        return cur.lastrowid


def load_strategies(active_only: bool = True) -> list[dict]:
    """
    Load all strategies from the DB.

    Parameters
    ----------
    active_only : if True, only return rows where active=1

    Returns
    -------
    List of dicts with all columns; strategy_json is parsed back to dict.
    """
    conn  = _get_conn()
    where = "WHERE active = 1" if active_only else ""
    sql   = f"SELECT * FROM user_strategies {where} ORDER BY id DESC"

    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql).fetchall()
    conn.row_factory = None

    result = []
    for row in rows:
        d = dict(row)
        try:
            d["strategy_json"] = json.loads(d["strategy_json"])
        except (json.JSONDecodeError, TypeError):
            pass
        result.append(d)

    return result


def get_strategy(strategy_id: int) -> Optional[dict]:
    """Fetch a single strategy by its id."""
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT * FROM user_strategies WHERE id = ?", (strategy_id,)
    ).fetchone()
    conn.row_factory = None

    if row is None:
        return None

    d = dict(row)
    try:
        d["strategy_json"] = json.loads(d["strategy_json"])
    except (json.JSONDecodeError, TypeError):
        pass
    return d


def toggle_strategy(strategy_id: int, active: bool) -> None:
    """Enable or disable a strategy."""
    conn = _get_conn()
    with _conn_lock:
        conn.execute(
            "UPDATE user_strategies SET active = ? WHERE id = ?",
            (1 if active else 0, strategy_id)
        )
        conn.commit()
    logging.info(f"[StrategyDB] Strategy id={strategy_id} active={active}.")


def delete_strategy(strategy_id: int) -> None:
    """Permanently delete a strategy."""
    conn = _get_conn()
    with _conn_lock:
        conn.execute("DELETE FROM user_strategies WHERE id = ?", (strategy_id,))
        conn.commit()
    logging.info(f"[StrategyDB] Deleted strategy id={strategy_id}.")


def update_last_triggered(strategy_id: int) -> None:
    """Update the last_triggered timestamp when a strategy fires."""
    conn = _get_conn()
    with _conn_lock:
        conn.execute(
            "UPDATE user_strategies SET last_triggered = ? WHERE id = ?",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), strategy_id)
        )
        conn.commit()


def list_strategy_names() -> list[dict]:
    """Return lightweight list of {id, name, active, stock_group} for display."""
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, name, active, stock_group, alert_whatsapp, created_at, last_triggered "
        "FROM user_strategies ORDER BY id DESC"
    ).fetchall()
    conn.row_factory = None
    return [dict(r) for r in rows]


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    # Save a test strategy
    test_parsed = {
        "name"            : "Test Strategy",
        "conditions"      : [
            {"indicator": "r2",           "operator": ">=", "value": 0.90, "status": "parsed"},
            {"indicator": "volume_ratio", "operator": ">=", "value": 1.5,  "status": "parsed"},
        ],
        "condition_logic" : "AND",
        "signal"          : "BUY",
    }

    sid = save_strategy(
        name          = "High R² Volume Surge",
        raw_text      = "r2 above 0.90 and volume spike, buy",
        strategy_json = test_parsed,
        stock_group   = "NIFTY50",
    )
    print(f"Saved strategy id={sid}")

    # Load all
    strategies = load_strategies()
    print(f"\nActive strategies: {len(strategies)}")
    for s in strategies:
        print(f"  [{s['id']}] {s['name']} | group={s['stock_group']} | "
              f"active={s['active']} | last_triggered={s['last_triggered']}")

    # Toggle off
    toggle_strategy(sid, active=False)
    print(f"\nToggled id={sid} to inactive.")

    # Load active only
    active = load_strategies(active_only=True)
    print(f"Active strategies after toggle: {len(active)}")

    # Delete
    delete_strategy(sid)
    print(f"Deleted id={sid}.")
    print(f"Strategies remaining: {len(load_strategies(active_only=False))}")
