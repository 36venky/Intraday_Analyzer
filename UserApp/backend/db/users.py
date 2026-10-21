"""
UserApp/backend/db/users.py
============================
SQLite CRUD for registered users.

Schema
------
  id               INTEGER  PRIMARY KEY AUTOINCREMENT
  name             TEXT     NOT NULL
  email            TEXT     UNIQUE NOT NULL
  hashed_password  TEXT     NOT NULL
  whatsapp_number  TEXT              -- e.g. "+917619109684"
  is_verified      INTEGER  DEFAULT 0
  otp              TEXT              -- 6-digit OTP (cleared after verify)
  otp_expires_at   TEXT              -- ISO datetime
  created_at       TEXT     NOT NULL
"""

import os
import json
import sqlite3
import threading
import logging
from datetime import datetime
from typing import Optional

_HERE    = os.path.dirname(os.path.abspath(__file__))
_DB_PATH = os.path.join(_HERE, "..", "data", "users.db")

_lock = threading.Lock()
_conn: Optional[sqlite3.Connection] = None

_DDL = """
CREATE TABLE IF NOT EXISTS users (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT    NOT NULL,
    email            TEXT    UNIQUE NOT NULL,
    hashed_password  TEXT    NOT NULL,
    whatsapp_number  TEXT,
    is_verified      INTEGER DEFAULT 0,
    otp              TEXT,
    otp_expires_at   TEXT,
    created_at       TEXT    NOT NULL
);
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
                _conn.execute(_DDL)
                _conn.commit()
    return _conn


# ── CRUD ─────────────────────────────────────────────────

def create_user(name: str, email: str, hashed_password: str) -> int:
    conn = _get_conn()
    with _lock:
        cur = conn.execute(
            "INSERT INTO users (name, email, hashed_password, created_at) VALUES (?,?,?,?)",
            (name, email, hashed_password, datetime.utcnow().isoformat()),
        )
        conn.commit()
    return cur.lastrowid


def get_user_by_email(email: str) -> Optional[dict]:
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.row_factory = None
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> Optional[dict]:
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.row_factory = None
    return dict(row) if row else None


def update_whatsapp(user_id: int, number: str) -> None:
    """Store/update the user's WhatsApp number (E.164 format, e.g. +917619109684)."""
    conn = _get_conn()
    with _lock:
        conn.execute(
            "UPDATE users SET whatsapp_number=?, is_verified=0 WHERE id=?",
            (number, user_id),
        )
        conn.commit()


def set_otp(user_id: int, otp: str, expires_at: str) -> None:
    conn = _get_conn()
    with _lock:
        conn.execute(
            "UPDATE users SET otp=?, otp_expires_at=? WHERE id=?",
            (otp, expires_at, user_id),
        )
        conn.commit()


def verify_otp(user_id: int) -> None:
    """Mark user's WhatsApp as verified and clear the OTP."""
    conn = _get_conn()
    with _lock:
        conn.execute(
            "UPDATE users SET is_verified=1, otp=NULL, otp_expires_at=NULL WHERE id=?",
            (user_id,),
        )
        conn.commit()


def update_profile(user_id: int, name: str) -> None:
    conn = _get_conn()
    with _lock:
        conn.execute("UPDATE users SET name=? WHERE id=?", (name, user_id))
        conn.commit()
