"""
Dimension/performance.py
========================
FIX #11 — Performance tracking now reads directly from the SQLite
signals DB (Data_Sets/signals.db) instead of parsing flat text files
with custom CSV parsers.

The snapshot DB (Data_Sets/snapshots.db) is used to reconstruct
entry/exit pairs when price is available.

All prior public API is preserved:
    calculate_performance(strategy, qty, capital) → dict
    sweep(qty, capital) → dict[str, dict]
    print_report(matrix, title)
    write_report(matrix, strategy)
"""

import os
import sys
import sqlite3
import logging
from datetime import datetime
from typing import Optional

_HERE         = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from Dependencies.Features.Tax import calculate_groww_intraday

_SIGNALS_DB  = os.path.join(_PROJECT_ROOT, "Data_Sets", "signals.db")
_SNAPSHOT_DB = os.path.join(_PROJECT_ROOT, "Data_Sets", "snapshots.db")
_SIGNALS_DIR = os.path.join(_PROJECT_ROOT, "Signals")

_DEFAULT_QTY     = 1
_DEFAULT_CAPITAL = 50_000

# All strategy table names that may exist in signals.db
_ALL_STRATEGIES = ["regression", "vol", "5ema", "ranges", "breakout"]


# =========================================================
# DB HELPERS
# =========================================================

def _db_rows(db_path: str, table: str, ticker: str = None,
             limit: int = 5000) -> list[dict]:
    """Read rows from a SQLite table; returns [] on any error."""
    if not os.path.exists(db_path):
        return []
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        where = "WHERE ticker = ?" if ticker else ""
        args  = (ticker,) if ticker else ()
        rows  = conn.execute(
            f'SELECT * FROM "{table}" {where} ORDER BY id ASC LIMIT {limit}',
            args,
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except sqlite3.Error as e:
        logging.warning(f"[performance] {db_path}/{table}: {e}")
        return []


def _list_tables(db_path: str) -> list[str]:
    if not os.path.exists(db_path):
        return []
    try:
        conn  = sqlite3.connect(db_path)
        rows  = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        conn.close()
        return [r[0] for r in rows]
    except sqlite3.Error:
        return []


# =========================================================
# TRADE PAIRING  (from snapshot rows)
# =========================================================

def _pair_from_snapshots(strategy: str) -> list[dict]:
    """
    Read snapshot rows for *strategy* and pair consecutive
    BUY/SELL signals per ticker into closed trades.
    """
    if strategy not in _list_tables(_SNAPSHOT_DB):
        return []

    rows = _db_rows(_SNAPSHOT_DB, strategy)
    open_pos: dict[str, dict] = {}
    trades: list[dict] = []

    for row in rows:
        ticker = row.get("ticker")
        price  = row.get("price")
        signal = (row.get("signal") or "").upper()
        ts     = row.get("timestamp", "")

        if not ticker or price is None:
            continue

        if ticker not in open_pos:
            position = "LONG" if signal in ("BUY", "REG") else "SHORT"
            open_pos[ticker] = {
                "ticker": ticker, "position": position,
                "entry": float(price), "entry_t": ts,
            }
        else:
            pending = open_pos.pop(ticker)
            trades.append({**pending, "exit": float(price), "exit_t": ts})

    return trades


# =========================================================
# METRICS
# =========================================================

def _safe_float(v) -> Optional[float]:
    try:
        return float(str(v).strip())
    except (ValueError, TypeError):
        return None


def _max_drawdown(pnls: list[float]) -> float:
    peak_eq = dd = 0.0
    equity  = 0.0
    for p in pnls:
        equity += p
        if equity > peak_eq:
            peak_eq = equity
        dd = min(dd, equity - peak_eq)
    return dd


def _compute_metrics(trades: list[dict], qty: int, capital: float) -> dict:
    if not trades:
        return _empty_matrix()

    pnls: list[float] = []
    total_charges = wins = losses = 0
    max_win = 0.0
    max_loss = 0.0
    cw = cl = mcw = mcl = 0
    details: list[dict] = []

    for t in trades:
        res    = calculate_groww_intraday(t["entry"], t["exit"], qty, t["position"])
        net    = res["Net Profit"]
        charge = res["Total Charges"]
        gross  = res["Gross Profit"]

        pnls.append(net)
        total_charges += charge

        if net > 0:
            wins += 1; max_win = max(max_win, net)
            cw += 1; cl = 0; mcw = max(mcw, cw)
        else:
            losses += 1; max_loss = min(max_loss, net)
            cl += 1; cw = 0; mcl = max(mcl, cl)

        details.append({
            "ticker": t["ticker"], "position": t["position"],
            "entry": round(t["entry"], 2), "exit": round(t["exit"], 2),
            "entry_time": t.get("entry_t", ""), "exit_time": t.get("exit_t", ""),
            "gross_profit": round(gross, 2),
            "charges": round(charge, 4),
            "net_profit": round(net, 2),
        })

    n      = len(pnls)
    net_pnl = round(sum(pnls), 2)
    wins_sum  = sum(p for p in pnls if p > 0)
    loss_sum  = sum(p for p in pnls if p <= 0)

    return {
        "total_signals": 0,
        "total_trades": n,
        "wins": wins, "losses": losses,
        "accuracy_pct": round(wins / n * 100, 2) if n else 0.0,
        "gross_pnl": round(sum(res["Gross Profit"]
                               for t in trades
                               for res in [calculate_groww_intraday(
                                   t["entry"], t["exit"], qty, t["position"])]), 2),
        "total_charges": round(total_charges, 4),
        "net_pnl": net_pnl,
        "roi_pct": round(net_pnl / capital * 100, 2) if capital else 0.0,
        "max_win": round(max_win, 2), "max_loss": round(max_loss, 2),
        "avg_win":  round(wins_sum / wins, 2)   if wins   else 0.0,
        "avg_loss": round(loss_sum / losses, 2) if losses else 0.0,
        "profit_factor": (
            round(abs(wins_sum) / abs(loss_sum), 2)
            if loss_sum != 0 else float("inf")
        ),
        "expectancy_per_trade": round(net_pnl / n, 2) if n else 0.0,
        "max_drawdown": round(_max_drawdown(pnls), 2),
        "max_consecutive_wins": mcw,
        "max_consecutive_losses": mcl,
        "trades": details,
    }


def _empty_matrix() -> dict:
    return {
        "total_signals": 0, "total_trades": 0,
        "wins": 0, "losses": 0, "accuracy_pct": 0.0,
        "gross_pnl": 0.0, "total_charges": 0.0,
        "net_pnl": 0.0, "roi_pct": 0.0,
        "max_win": 0.0, "max_loss": 0.0,
        "avg_win": 0.0, "avg_loss": 0.0,
        "profit_factor": 0.0, "expectancy_per_trade": 0.0,
        "max_drawdown": 0.0,
        "max_consecutive_wins": 0, "max_consecutive_losses": 0,
        "trades": [],
    }


# =========================================================
# PUBLIC API
# =========================================================

def calculate_performance(
    strategy: str,
    qty: int   = _DEFAULT_QTY,
    capital: float = _DEFAULT_CAPITAL,
) -> dict:
    trades = _pair_from_snapshots(strategy)
    n_signals = len(_db_rows(_SIGNALS_DB, strategy)) if strategy in _list_tables(_SIGNALS_DB) else 0
    matrix = _compute_metrics(trades, qty=qty, capital=capital)
    matrix["total_signals"] = n_signals
    write_report(matrix, strategy=strategy)
    return matrix


def sweep(qty: int = _DEFAULT_QTY, capital: float = _DEFAULT_CAPITAL) -> dict[str, dict]:
    tables = _list_tables(_SNAPSHOT_DB)
    strats = [s for s in _ALL_STRATEGIES if s in tables] or _ALL_STRATEGIES
    return {s: calculate_performance(s, qty=qty, capital=capital) for s in strats}


# =========================================================
# REPORTING
# =========================================================

def write_report(matrix: dict, strategy: str = "strategy") -> None:
    os.makedirs(_SIGNALS_DIR, exist_ok=True)
    out = os.path.join(_SIGNALS_DIR, f"Performance_{strategy}.txt")
    m   = matrix
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sep = "=" * 60
    lines = [
        sep,
        f"  Performance Matrix  —  {strategy.upper()}",
        f"  Generated : {now}", sep, "",
        "[ Signals & Trades ]",
        f"  Total Signals  : {m['total_signals']}",
        f"  Closed Trades  : {m['total_trades']}",
        f"  Wins           : {m['wins']}",
        f"  Losses         : {m['losses']}",
        f"  Accuracy       : {m['accuracy_pct']:.2f}%", "",
        "[ P&L ]",
        f"  Gross P&L      : {m['gross_pnl']:,.2f}",
        f"  Total Charges  : {m['total_charges']:,.4f}",
        f"  Net P&L        : {m['net_pnl']:,.2f}",
        f"  ROI            : {m['roi_pct']:.2f}%", "",
        "[ Risk ]",
        f"  Max Win        : {m['max_win']:,.2f}",
        f"  Max Loss       : {m['max_loss']:,.2f}",
        f"  Profit Factor  : {m['profit_factor']:.2f}x",
        f"  Max Drawdown   : {m['max_drawdown']:,.2f}", sep,
    ]
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    logging.info(f"[Performance] Report → {out}")


def print_report(matrix: dict, title: str = "Strategy") -> None:
    m = matrix
    print(f"\n{'='*50}\n  {title.upper()}\n{'='*50}")
    print(f"  Trades: {m['total_trades']}  Wins: {m['wins']}  "
          f"Losses: {m['losses']}  Accuracy: {m['accuracy_pct']:.1f}%")
    print(f"  Net P&L: ₹{m['net_pnl']:,.2f}  ROI: {m['roi_pct']:.2f}%  "
          f"PF: {m['profit_factor']:.2f}x  DD: ₹{m['max_drawdown']:,.2f}")


if __name__ == "__main__":
    results = sweep(qty=1, capital=18_000)
    for name, mx in results.items():
        print_report(mx, title=name)
