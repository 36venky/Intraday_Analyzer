"""
Data_Manager/tickers.py
========================
FIX #21 — Ticker lists were 11 opaque numbered Python lists (1 100+
           lines each) with no metadata and no structured lookup.

Now backed by tickers.json:
    [{"symbol": "IRCTC.NS", "batch": 9, "active": true}, ...]

Backward-compatible API is preserved:
    get_ticker(batch_num)  → list[str]   (same as before)
    get_all_tickers()      → list[str]   (same as before)

New helpers:
    get_active_tickers()   → only symbols with active=true
    add_ticker(...)        → append and persist
    set_active(sym, bool)  → toggle active flag and persist
"""

import os
import json
import logging
from typing import Optional

_HERE      = os.path.dirname(os.path.abspath(__file__))
_JSON_PATH = os.path.join(_HERE, "tickers.json")


# =========================================================
# LOAD
# =========================================================

def _load() -> list[dict]:
    if not os.path.exists(_JSON_PATH):
        logging.warning(f"tickers.json not found at {_JSON_PATH}. Returning [].")
        return []
    with open(_JSON_PATH, encoding="utf-8") as f:
        return json.load(f)


def _save(data: list[dict]) -> None:
    with open(_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# =========================================================
# PUBLIC API  (backward-compatible)
# =========================================================

def get_ticker(batch_num: int) -> list[str]:
    """Return symbols for the given batch number (1–11)."""
    return [
        r["symbol"] for r in _load()
        if r.get("batch") == batch_num and r.get("active", True)
    ]


def get_all_tickers() -> list[str]:
    """Return all active ticker symbols across all batches."""
    return [r["symbol"] for r in _load() if r.get("active", True)]


# =========================================================
# NEW HELPERS
# =========================================================

def get_active_tickers() -> list[str]:
    """Alias for get_all_tickers() — explicit name."""
    return get_all_tickers()


def add_ticker(symbol: str, batch: int, active: bool = True) -> None:
    """Append a new ticker and persist to tickers.json."""
    data = _load()
    syms = {r["symbol"] for r in data}
    if symbol in syms:
        logging.info(f"Ticker {symbol} already exists — skipping.")
        return
    data.append({"symbol": symbol, "batch": batch, "active": active})
    _save(data)
    logging.info(f"Added {symbol} (batch={batch}, active={active}).")


def set_active(symbol: str, active: bool) -> None:
    """Toggle the active flag for a symbol and persist."""
    data = _load()
    for r in data:
        if r["symbol"] == symbol:
            r["active"] = active
            _save(data)
            logging.info(f"Set {symbol} active={active}.")
            return
    logging.warning(f"set_active: {symbol} not found in tickers.json.")


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    all_t = get_all_tickers()
    print(f"Total active tickers : {len(all_t)}")
    print(f"Batch 1 sample       : {get_ticker(1)[:5]}")
    print(f"Batch 9 sample       : {get_ticker(9)[:5]}")
